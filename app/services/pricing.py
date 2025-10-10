"""
Pricing calculation dengan support untuk OpenAI dan Azure OpenAI
Menggunakan LiteLLM untuk auto-update pricing dari berbagai providers
"""
import logging
from typing import Optional, Dict
from functools import lru_cache

try:
    import litellm
    from litellm import completion_cost, model_cost
    LITELLM_AVAILABLE = True
except ImportError:
    LITELLM_AVAILABLE = False
    logging.warning("LiteLLM not available. Using fallback pricing.")


# Fallback pricing jika LiteLLM tidak tersedia atau model tidak ditemukan
FALLBACK_PRICING = {
    # OpenAI Models
    "gpt-4": {"prompt": 0.03, "completion": 0.06},
    "gpt-4-32k": {"prompt": 0.06, "completion": 0.12},
    "gpt-4-turbo": {"prompt": 0.01, "completion": 0.03},
    "gpt-4-turbo-preview": {"prompt": 0.01, "completion": 0.03},
    "gpt-4-1106-preview": {"prompt": 0.01, "completion": 0.03},
    "gpt-4o": {"prompt": 0.005, "completion": 0.015},
    "gpt-4o-2024-05-13": {"prompt": 0.005, "completion": 0.015},
    "gpt-4o-mini": {"prompt": 0.00015, "completion": 0.0006},
    "gpt-4o-mini-2024-07-18": {"prompt": 0.00015, "completion": 0.0006},
    "gpt-3.5-turbo": {"prompt": 0.0005, "completion": 0.0015},
    "gpt-3.5-turbo-16k": {"prompt": 0.003, "completion": 0.004},
    "gpt-3.5-turbo-1106": {"prompt": 0.001, "completion": 0.002},

    # Azure OpenAI (pricing bisa berbeda per region)
    "azure/gpt-4": {"prompt": 0.03, "completion": 0.06},
    "azure/gpt-4-32k": {"prompt": 0.06, "completion": 0.12},
    "azure/gpt-4-turbo": {"prompt": 0.01, "completion": 0.03},
    "azure/gpt-4o": {"prompt": 0.005, "completion": 0.015},
    "azure/gpt-4o-mini": {"prompt": 0.00015, "completion": 0.0006},
    "azure/gpt-35-turbo": {"prompt": 0.0005, "completion": 0.0015},
    "azure/gpt-35-turbo-16k": {"prompt": 0.003, "completion": 0.004},
}


class PricingManager:
    """Manager untuk pricing calculation dengan multi-provider support"""

    def __init__(self):
        self.logger = logging.getLogger(__name__)
        if LITELLM_AVAILABLE:
            self.logger.info("LiteLLM pricing engine initialized")
        else:
            self.logger.warning("Using fallback pricing (LiteLLM not available)")

    def detect_provider(self, base_url: str) -> str:
        """
        Detect provider dari base URL

        @param base_url - API base URL
        @returns Provider name ('openai', 'azure', atau 'unknown')
        """
        base_url_lower = base_url.lower()

        if "azure" in base_url_lower or "openai.azure.com" in base_url_lower:
            return "azure"
        elif "openai.com" in base_url_lower or "api.openai.com" in base_url_lower:
            return "openai"
        else:
            return "unknown"

    def normalize_model_name(self, model: str, provider: str) -> str:
        """
        Normalize model name untuk pricing lookup

        @param model - Model name dari request
        @param provider - Provider name (openai/azure)
        @returns Normalized model name
        """
        # Azure models might have deployment names, normalize them
        if provider == "azure":
            # Azure models bisa punya prefix atau custom deployment names
            # Normalize ke format yang LiteLLM recognize
            if not model.startswith("azure/"):
                # Common Azure deployment name mappings
                azure_mappings = {
                    "gpt-35-turbo": "azure/gpt-35-turbo",
                    "gpt-4": "azure/gpt-4",
                    "gpt-4-32k": "azure/gpt-4-32k",
                    "gpt-4-turbo": "azure/gpt-4-turbo",
                    "gpt-4o": "azure/gpt-4o",
                    "gpt-4o-mini": "azure/gpt-4o-mini",
                }
                return azure_mappings.get(model, f"azure/{model}")
            return model

        return model

    @lru_cache(maxsize=128)
    def get_model_pricing(self, model: str, provider: str = "openai") -> Dict[str, float]:
        """
        Get pricing untuk specific model dan provider

        @param model - Model name
        @param provider - Provider name (openai/azure/unknown)
        @returns Dict dengan 'prompt' dan 'completion' pricing per 1K tokens
        """
        normalized_model = self.normalize_model_name(model, provider)

        # Try LiteLLM first
        if LITELLM_AVAILABLE:
            try:
                # LiteLLM stores pricing in model_cost dictionary
                if normalized_model in model_cost:
                    cost_info = model_cost[normalized_model]
                    return {
                        "prompt": cost_info.get("input_cost_per_token", 0) * 1000,
                        "completion": cost_info.get("output_cost_per_token", 0) * 1000
                    }

                # Try without provider prefix untuk OpenAI models
                if provider == "openai" and model in model_cost:
                    cost_info = model_cost[model]
                    return {
                        "prompt": cost_info.get("input_cost_per_token", 0) * 1000,
                        "completion": cost_info.get("output_cost_per_token", 0) * 1000
                    }
            except Exception as e:
                self.logger.warning(f"Error getting pricing from LiteLLM: {e}")

        # Fallback to our pricing table
        if normalized_model in FALLBACK_PRICING:
            return FALLBACK_PRICING[normalized_model]

        if model in FALLBACK_PRICING:
            return FALLBACK_PRICING[model]

        # Unknown model - use conservative estimate
        self.logger.warning(f"Unknown model '{model}' (provider: {provider}), using conservative pricing")
        return {"prompt": 0.01, "completion": 0.03}

    def calculate_cost(
        self,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        provider: str = "openai"
    ) -> float:
        """
        Calculate cost untuk request

        @param model - Model name
        @param prompt_tokens - Number of prompt tokens
        @param completion_tokens - Number of completion tokens
        @param provider - Provider name (openai/azure/unknown)
        @returns Total cost in USD
        """
        pricing = self.get_model_pricing(model, provider)

        prompt_cost = (prompt_tokens / 1000) * pricing["prompt"]
        completion_cost = (completion_tokens / 1000) * pricing["completion"]

        total_cost = prompt_cost + completion_cost

        self.logger.debug(
            f"Cost calculation: {model} ({provider}) - "
            f"{prompt_tokens} prompt + {completion_tokens} completion = ${total_cost:.6f}"
        )

        return total_cost

    def calculate_cost_from_response(self, response_data: dict, provider: str = "openai") -> Optional[float]:
        """
        Calculate cost langsung dari OpenAI response

        @param response_data - Response JSON dari OpenAI
        @param provider - Provider name
        @returns Cost in USD atau None jika tidak bisa calculate
        """
        try:
            if "usage" not in response_data:
                return None

            usage = response_data["usage"]
            model = response_data.get("model", "unknown")

            return self.calculate_cost(
                model=model,
                prompt_tokens=usage.get("prompt_tokens", 0),
                completion_tokens=usage.get("completion_tokens", 0),
                provider=provider
            )
        except Exception as e:
            self.logger.error(f"Error calculating cost from response: {e}")
            return None

    def get_all_supported_models(self) -> Dict[str, Dict[str, float]]:
        """
        Get list semua supported models dan pricing

        @returns Dict of model -> pricing info
        """
        all_models = {}

        # Add from LiteLLM
        if LITELLM_AVAILABLE:
            try:
                for model_name, cost_info in model_cost.items():
                    all_models[model_name] = {
                        "prompt": cost_info.get("input_cost_per_token", 0) * 1000,
                        "completion": cost_info.get("output_cost_per_token", 0) * 1000,
                        "source": "litellm"
                    }
            except Exception as e:
                self.logger.warning(f"Error loading LiteLLM models: {e}")

        # Add fallback pricing
        for model_name, pricing in FALLBACK_PRICING.items():
            if model_name not in all_models:
                all_models[model_name] = {
                    **pricing,
                    "source": "fallback"
                }

        return all_models

    def list_all_models(self) -> Dict[str, Dict]:
        """
        List all supported models with pricing info
        Alias for get_all_supported_models untuk compatibility

        @returns Dict of model -> pricing info
        """
        return self.get_all_supported_models()

    def update_model_pricing(self, model: str, prompt_price: float, completion_price: float) -> None:
        """
        Update pricing untuk specific model (runtime override)

        @param model - Model name
        @param prompt_price - Prompt price per 1K tokens
        @param completion_price - Completion price per 1K tokens
        """
        # Add to fallback pricing
        FALLBACK_PRICING[model] = {
            "prompt": prompt_price,
            "completion": completion_price
        }

        # Clear cache untuk model ini
        self.get_model_pricing.cache_clear()

        self.logger.info(f"Updated pricing for {model}: prompt=${prompt_price}, completion=${completion_price}")


# Global singleton instance
pricing_manager = PricingManager()


# Convenience functions
def calculate_cost(model: str, prompt_tokens: int, completion_tokens: int, provider: str = "openai") -> float:
    """Convenience function untuk calculate cost"""
    return pricing_manager.calculate_cost(model, prompt_tokens, completion_tokens, provider)


def detect_provider(base_url: str) -> str:
    """Convenience function untuk detect provider"""
    return pricing_manager.detect_provider(base_url)


def get_supported_models() -> Dict[str, Dict[str, float]]:
    """Convenience function untuk get supported models"""
    return pricing_manager.get_all_supported_models()
