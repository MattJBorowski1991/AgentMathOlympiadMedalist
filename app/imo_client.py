import itertools
import logging
import sys
import threading
import time
from datetime import datetime
from typing import Any, Optional, TextIO
from uuid import uuid4

import httpx

# Set up file logging with timestamp
output_filename = f'imo_client_output_{datetime.now().strftime("%Y%m%d_%H%M%S")}.txt'
original_stdout = sys.stdout

class Tee:
    def __init__(self, *files):
        self.files = files

    def write(self, obj):
        for f in self.files:
            f.write(obj)
            f.flush()

    def flush(self):
        for f in self.files:
            f.flush()

# Open the log file and set up the Tee
try:
    log_file = open(output_filename, 'w', encoding='utf-8')
    sys.stdout = Tee(sys.stdout, log_file)
    print(f"Logging output to: {output_filename}")
except Exception as e:
    print(f"Warning: Could not open log file: {e}")

class Spinner:
    _consecutive_count = 0
    
    def __init__(self, message: str = "Processing", delay: float = 0.1, max_consecutive: int = 2):
        self.spinner = itertools.cycle(['⠋', '⠙', '⠹', '⠸', '⠼', '⠴', '⠦', '⠧', '⠇', '⠏'])
        self.delay = delay
        self.message = message
        self.max_consecutive = max_consecutive
        self._should_display = True
        
        # Check if we should display this spinner
        if self.message == "Agent is thinking" and Spinner._consecutive_count >= self.max_consecutive:
            self._should_display = False
        elif self.message == "Agent is thinking":
            Spinner._consecutive_count += 1
        self.message = message
        self.running = False
        self.spinner_thread: Optional[threading.Thread] = None
        self.stop_event = threading.Event()

    def spin(self):
        start_time = time.time()
        message = f"{self.message}"
        last_seconds = -1
        max_length = 0
        
        try:
            while not self.stop_event.is_set():
                elapsed = int(time.time() - start_time)
                minutes = elapsed // 60
                seconds = elapsed % 60
                
                # Only update if seconds have changed
                if seconds != last_seconds:
                    if minutes == 0 and seconds == 0:
                        time_text = "less than a minute"
                    else:
                        time_text = f"{minutes} minute(s)"
                    output = f"\r{message} for {time_text}..."
                    # Pad with spaces to clear any previous longer output
                    if len(output) < max_length:
                        output = output.ljust(max_length)
                    else:
                        max_length = len(output)
                    sys.stdout.write(output)
                    sys.stdout.flush()
                    last_seconds = seconds
                
                # Small sleep to prevent CPU overuse
                time.sleep(0.1)
        finally:
            # Always clear the line when done
            sys.stdout.write("\r" + " " * max_length + "\r")
            sys.stdout.flush()

    def __enter__(self):
        self.running = True
        self.stop_event.clear()
        self.spinner_thread = threading.Thread(target=self.spin)
        self.spinner_thread.daemon = True
        self.spinner_thread.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop_event.set()
        if self.spinner_thread is not None:
            self.spinner_thread.join()
        # Clear the line when done
        if self._should_display:
            sys.stdout.write('\r' + ' ' * (len(self.message) + 3) + '\r')
            sys.stdout.flush()
        # Reset the counter if this was a "thinking" spinner
        if self.message == "Agent is thinking" and Spinner._consecutive_count > 0:
            Spinner._consecutive_count -= 1

from a2a.client import A2ACardResolver, A2AClient
from a2a.types import (
    AgentCard,
    MessageSendParams,
    SendMessageRequest,
    SendStreamingMessageRequest,
)

import os


PUBLIC_AGENT_CARD_PATH = '/.well-known/agent.json'
EXTENDED_AGENT_CARD_PATH = '/agent/authenticatedExtendedCard'
PROMPT_DIR = "prompts"
MATH_PROBLEM_DIR = "imo_problems"

# Load all .md files from the prompts directory
prompts = {}
for filename in os.listdir(PROMPT_DIR):
    if filename.endswith('.md'):
        with open(os.path.join(PROMPT_DIR, filename), 'r', encoding='utf-8') as f:
            prompt_name = os.path.splitext(filename)[0]  # Remove .md extension
            prompts[prompt_name] = f.read()

imo_problems = {}
for filename in os.listdir(MATH_PROBLEM_DIR):
    if filename.endswith('.md'):
        with open(os.path.join(MATH_PROBLEM_DIR, filename), 'r', encoding='utf-8') as f:
            math_problem_name = os.path.splitext(filename)[0]  # Remove .md extension
            imo_problems[math_problem_name] = f.read()


async def send_agent_message(client, prompt_text: str) -> dict:
    """Helper function to send a message to the agent and return the parsed response.
    
    Args:
        client: The A2AClient instance
        prompt_text: The text prompt to send to the agent
        
    Returns:
        dict: The parsed response data
    """
    send_message_payload = {
        'message': {
            'role': 'user',
            'parts': [{'kind': 'text', 'text': prompt_text}],
            'message_id': uuid4().hex,
        },
    }
    
    request = SendMessageRequest(
        id=str(uuid4()),
        params=MessageSendParams(**send_message_payload)
    )
    
    response = await client.send_message(request, http_kwargs={"timeout": 100000.0})
    return response.model_dump(mode='json', exclude_none=True)


async def main() -> None:
    # Configure logging to show INFO level messages
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)  # Get a logger instance

    # --8<-- [start:A2ACardResolver]

    base_url = 'http://localhost:10000'

    async with httpx.AsyncClient() as httpx_client:
        # Initialize A2ACardResolver
        resolver = A2ACardResolver(
            httpx_client=httpx_client,
            base_url=base_url,
            # agent_card_path uses default, extended_agent_card_path also uses default
        )
        # --8<-- [end:A2ACardResolver]

        # Fetch Public Agent Card and Initialize Client
        final_agent_card_to_use: AgentCard | None = None

        try:
            logger.info(
                f'Attempting to fetch public agent card from: {base_url}{PUBLIC_AGENT_CARD_PATH}'
            )
            _public_card = (
                await resolver.get_agent_card()
            )  # Fetches from default public path
            logger.info('Successfully fetched public agent card:')
            logger.info(
                _public_card.model_dump_json(indent=2, exclude_none=True)
            )
            final_agent_card_to_use = _public_card
            logger.info(
                '\nUsing PUBLIC agent card for client initialization (default).'
            )

            if _public_card.supports_authenticated_extended_card:
                try:
                    logger.info(
                        '\nPublic card supports authenticated extended card. '
                        'Attempting to fetch from: '
                        f'{base_url}{EXTENDED_AGENT_CARD_PATH}'
                    )
                    auth_headers_dict = {
                        'Authorization': 'Bearer dummy-token-for-extended-card'
                    }
                    _extended_card = await resolver.get_agent_card(
                        relative_card_path=EXTENDED_AGENT_CARD_PATH,
                        http_kwargs={'headers': auth_headers_dict},
                    )
                    logger.info(
                        'Successfully fetched authenticated extended agent card:'
                    )
                    logger.info(
                        _extended_card.model_dump_json(
                            indent=2, exclude_none=True
                        )
                    )
                    final_agent_card_to_use = (
                        _extended_card  # Update to use the extended card
                    )
                    logger.info(
                        '\nUsing AUTHENTICATED EXTENDED agent card for client '
                        'initialization.'
                    )
                except Exception as e_extended:
                    logger.warning(
                        f'Failed to fetch extended agent card: {e_extended}. '
                        'Will proceed with public card.',
                        exc_info=True,
                    )
            elif (
                _public_card
            ):  # supports_authenticated_extended_card is False or None
                logger.info(
                    '\nPublic card does not indicate support for an extended card. Using public card.'
                )

        except Exception as e:
            logger.error(
                f'Critical error fetching public agent card: {e}', exc_info=True
            )
            raise RuntimeError(
                'Failed to fetch the public agent card. Cannot continue.'
            ) from e

        # --8<-- [start:send_message]
        client = A2AClient(
            httpx_client=httpx_client, agent_card=final_agent_card_to_use
        )
        logger.info('A2AClient initialized.')



        try:
            # Store the problem in a variable to avoid repeated dictionary lookups
            current_problem = imo_problems['imo_2025_problem_4']
            
            # 1. math problem and instructions ---------------------------------------
            core_instructions_prompt = f"{prompts['core_instructions']}{current_problem}"
            print(f"\n\n----------------------------------------- Math problem and instructions -----------------------------------------")
            print(f"{core_instructions_prompt}")

            print(f"\n\n----------------------------------------- Initial solution -----------------------------------------")

            with Spinner("Agent is thinking"):
                response_data_core_instructions = await send_agent_message(client, core_instructions_prompt)

            initial_solution = response_data_core_instructions['result']['artifacts'][0]['parts'][0]['text']

            print(initial_solution)

            # 2. self-improvement -----------------------------
            self_improvement_prompt = f"{prompts['self_improvement']}\n\n######### IMO problem #########\n{current_problem} \n\n######### Initial solution #########\n{initial_solution}"

            print(f"\n\n----------------------------------------- Self-improvement request -----------------------------------------\n\n")
            print(f"{self_improvement_prompt}")

            print(f"\n\n----------------------------------------- Response to Self-improvement request -----------------------------------------\n\n")
            with Spinner("Agent is thinking"):
                response_self_improvement_data = await send_agent_message(client, self_improvement_prompt)

            improved_solution = response_self_improvement_data['result']['artifacts'][0]['parts'][0]['text']    
            print(improved_solution)

        except Exception as e:
            print(f"Error processing response: {e}")



        i = 0
        consecutive_positive_verifications = 0
        is_problem_solved = False
        while i < 10:
            try:
                # 3. verification ---------------------------------
                print(f"\n\n----------------------------------------- Verification request {i+1} -----------------------------------------\n\n")
                verification_prompt = f"{prompts['verification_start']}\n\n{current_problem}\n\n======================================================================\n######### Solution #########\n\n{improved_solution}\n\n{prompts['verification_end']}"
                
                print(f"{verification_prompt}")

 
                print(f"\n\n----------------------------------------- Response to Verification request {i+1} -----------------------------------------\n\n")

                with Spinner("Agent is thinking"):
                    response_verification_data = await send_agent_message(client, verification_prompt)
 
                # print(f"\verification response data:\n{response_verification_data}\n")
                # Extract the agent's response from response_verification_data
                verification_response = response_verification_data.get('result', {}).get('artifacts', [{}])[0].get('parts', [{}])[0].get('text', '')
                print(f"Verification response:\n{verification_response}\n")

                print(f"\n\n----------------------------------------- Verification binary request {i+1} -----------------------------------------\n\n")
                
                verification_binary_prompt = f"{prompts['verification_binary']}\n\n{verification_response}"
               
                print(f"{verification_binary_prompt}")
                
                with Spinner("Agent is thinking"):
                    response_verification_binary_data = await send_agent_message(client, verification_binary_prompt)
                print(f"\n\n----------------------------------------- Response to Verification binary request {i+1} -----------------------------------------\n\n")
                # print(f"Verification binary data: {response_verification_binary_data}\n\n")

                verification_binary_result = response_verification_binary_data.get('result', {}).get('artifacts', [{}])[0].get('parts', [{}])[0].get('text', '').strip()
                print(f"Verification binary result: {verification_binary_result}\n\n")


                if verification_binary_result == '1':
                    consecutive_positive_verifications += 1
                else:
                    consecutive_positive_verifications = 0

                if (consecutive_positive_verifications == 5):
                    is_problem_solved = True
                    break

                # bug report review----------------------------------------------------------------

                bug_report_review_prompt = f"{prompts['bug_report_review_start']}\n{verification_response}\n\n{prompts['bug_report_review_end']}"

                print(f"\n\n----------------------------------------- Bug report review request {i+1} -----------------------------------------\n\n")
                print(f"{bug_report_review_prompt}")
 
                print(f"\n\n----------------------------------------- Response to Bug report review request {i+1} -----------------------------------------\n\n")
                with Spinner("Agent is thinking"):
                    response_bug_report_review_data = await send_agent_message(client, bug_report_review_prompt)
               
                
                # print(f"Bug report review data: {response_bug_report_review_data}\n\n")

                response_bug_report_review = response_bug_report_review_data.get('result', {}).get('artifacts', [{}])[0].get('parts', [{}])[0].get('text', '').strip()
                print(f"Response bug report review: {response_bug_report_review}\n\n")

                # solution correction----------------------------------------------------------------

                solution_correction_prompt = f"{prompts['solution_correction_start']}\n{current_problem}\n\n### Current Solution ###\n\n{verification_response}\n\n### Revised Bug Report ###\n\n{response_bug_report_review}\n\n{prompts['solution_correction_end']}"

                print(f"\n\n----------------------------------------- Solution correction request {i+1} -----------------------------------------\n\n")
                print(f"{solution_correction_prompt}")

                print(f"\n\n----------------------------------------- Response to Solution correction request {i+1} -----------------------------------------\n\n")
                # print(f"Solution correction data: {response_solution_correction_data}\n\n")

                with Spinner("Agent is thinking"):
                    response_solution_correction_data = await send_agent_message(client, solution_correction_prompt)

                response_solution_correction = response_solution_correction_data.get('result', {}).get('artifacts', [{}])[0].get('parts', [{}])[0].get('text', '').strip()
                print(f"Solution correction: \n\n{response_solution_correction}\n\n")

            except Exception as e:
                print(f"Error processing response: {e}")
            
            i += 1

        if is_problem_solved:
            print("\n\n THE PROBLEM HAS BEEN SOLVED\n\n")    
        else:
            print("\n\n FAILED TO SOLVE THE PROBLEM AFTER MAXIMUM ATTEMPTS\n\n")    

if __name__ == '__main__':
    import asyncio
    import atexit
    import time
       
    try:
        start_time = time.time()
        asyncio.run(main())
        elapsed = time.time() - start_time
        print(f"Total time taken: {elapsed/60:.1f} minutes")
    except Exception as e:
        print(f"An error occurred: {e}")
        raise
