"""
Example client for testing GPT Usage Limiter

Supports both OpenAI and Azure OpenAI APIs through the proxy.
"""
import os
import sys
from openai import OpenAI, AzureOpenAI


def get_config():
    """
    Get configuration from environment variables or command line arguments.

    Returns:
        dict: Configuration dictionary
    """
    use_azure = os.getenv("USE_AZURE_OPENAI", "false").lower() == "true"

    if use_azure:
        return {
            "provider": "azure",
            "api_key": os.getenv("AZURE_OPENAI_API_KEY"),
            "azure_endpoint": os.getenv("AZURE_OPENAI_ENDPOINT"),
            "api_version": os.getenv("AZURE_API_VERSION", "2024-08-01-preview"),
            "deployment_name": os.getenv("AZURE_DEPLOYMENT_NAME", "gpt-4o-mini"),
            "limiter_code": sys.argv[1] if len(sys.argv) > 1 else os.getenv("LIMITER_CODE", ""),
        }
    else:
        return {
            "provider": "openai",
            "api_key": os.getenv("OPENAI_API_KEY"),
            "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            "limiter_code": sys.argv[1] if len(sys.argv) > 1 else os.getenv("LIMITER_CODE", ""),
        }


def create_client(config):
    """
    Create OpenAI or AzureOpenAI client based on configuration.

    Arguments:
        config: Configuration dictionary

    Returns:
        OpenAI or AzureOpenAI client instance
    """
    proxy_url = f"http://localhost:8000/v1/{config['limiter_code']}"

    if config["provider"] == "azure":
        print(f"Provider: Azure OpenAI")
        print(f"API Key: {config['api_key'][:20] if config['api_key'] else 'Not set'}...")
        print(f"Azure Endpoint: {config['azure_endpoint']}")
        print(f"Deployment: {config['deployment_name']}")
        print(f"Limiter Code: {config['limiter_code']}")
        print(f"Proxy URL: {proxy_url}\n")

        return AzureOpenAI(
            api_key=config["api_key"],
            api_version=config["api_version"],
            azure_endpoint=proxy_url,
        )
    else:
        print(f"Provider: OpenAI")
        print(f"API Key: {config['api_key'][:20] if config['api_key'] else 'Not set'}...")
        print(f"Model: {config['model']}")
        print(f"Limiter Code: {config['limiter_code']}")
        print(f"Proxy URL: {proxy_url}\n")

        return OpenAI(
            api_key=config["api_key"],
            base_url=proxy_url,
        )


def test_chat_completion(client, config):
    """
    Test single chat completion request.

    Arguments:
        client: OpenAI or AzureOpenAI client
        config: Configuration dictionary
    """
    try:
        print("Testing chat completion...\n")

        model = config.get("deployment_name") if config["provider"] == "azure" else config.get("model")

        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": "Say hello in 5 words or less!"}
            ],
            max_tokens=50
        )

        print("Success!")
        print(f"Response: {response.choices[0].message.content}")
        print(f"Tokens used: {response.usage.total_tokens}")
        print(f"  Prompt: {response.usage.prompt_tokens}")
        print(f"  Completion: {response.usage.completion_tokens}")

        return True

    except Exception as error:
        print(f"Error: {error}")
        return False


def test_budget_limit(client, config, num_requests=5):
    """
    Test budget limiting with multiple requests.

    Arguments:
        client: OpenAI or AzureOpenAI client
        config: Configuration dictionary
        num_requests: Number of requests to send
    """
    print(f"\nTesting budget limit with {num_requests} requests...")
    print("=" * 60 + "\n")

    model = config.get("deployment_name") if config["provider"] == "azure" else config.get("model")
    success_count = 0
    budget_exceeded = False

    for i in range(num_requests):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": f"Count from 1 to {i+1} in words."}],
                max_tokens=50
            )

            success_count += 1
            tokens = response.usage.total_tokens
            print(f"[{i+1}/{num_requests}] Success")
            print(f"  Tokens: {tokens}")
            print(f"  Response: {response.choices[0].message.content[:50]}...")

        except Exception as error:
            error_str = str(error)

            if "budget" in error_str.lower() or "limit" in error_str.lower():
                budget_exceeded = True
                print(f"[{i+1}/{num_requests}] Budget limit reached")
                print(f"  {error}")
            else:
                print(f"[{i+1}/{num_requests}] Failed")
                print(f"  {error}")

    print("\n" + "=" * 60)
    print("Summary:")
    print(f"  Successful requests: {success_count}/{num_requests}")
    if budget_exceeded:
        print(f"  Budget limit was reached during testing")
    print("=" * 60)


def print_usage_instructions():
    """Print usage instructions for the example client."""
    print("\n" + "=" * 60)
    print("USAGE INSTRUCTIONS")
    print("=" * 60)
    print("\nFor OpenAI:")
    print("  export OPENAI_API_KEY='your-api-key'")
    print("  export LIMITER_CODE='your-limiter-code'")
    print("  export OPENAI_MODEL='gpt-4o-mini'  # Optional")

    print("\nFor Azure OpenAI:")
    print("  export USE_AZURE_OPENAI='true'")
    print("  export AZURE_OPENAI_API_KEY='your-api-key'")
    print("  export AZURE_OPENAI_ENDPOINT='https://your-resource.openai.azure.com'")
    print("  export AZURE_DEPLOYMENT_NAME='gpt-4o-mini'")
    print("  export LIMITER_CODE='your-limiter-code'")

    print("\nRun the example:")
    print("  python example_client.py [limiter_code]")

    print("\nMonitor usage:")
    print("  Dashboard: http://localhost:8000")
    print("=" * 60 + "\n")


def main():
    """Main function to run the example client."""
    print("=" * 60)
    print("GPT Usage Limiter - Example Client")
    print("=" * 60)

    config = get_config()

    if not config.get("api_key"):
        print("\nError: API key is not set!")
        print_usage_instructions()
        sys.exit(1)

    if not config.get("limiter_code"):
        print("\nError: Limiter code is not set!")
        print("Please provide limiter code via environment variable or command line argument.")
        print_usage_instructions()
        sys.exit(1)

    print()

    try:
        client = create_client(config)
    except Exception as error:
        print(f"Error creating client: {error}")
        sys.exit(1)

    success = test_chat_completion(client, config)

    if not success:
        print("\nFirst request failed. Check your configuration and try again.")
        sys.exit(1)

    test_budget_limit(client, config, num_requests=5)

    print("\n" + "=" * 60)
    print("Testing complete!")
    print("Check the dashboard for detailed statistics:")
    print("  http://localhost:8000")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
