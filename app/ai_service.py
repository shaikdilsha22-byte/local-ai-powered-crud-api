"""Client service for communicating with a locally running Ollama server."""

import logging

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class OllamaServiceError(Exception):
    """Base exception for Ollama integration errors."""


class OllamaConnectionError(OllamaServiceError):
    """Raised when the local Ollama server cannot be reached."""


class OllamaModelNotFoundError(OllamaServiceError):
    """Raised when the configured Ollama model is not installed locally."""


class OllamaTimeoutError(OllamaServiceError):
    """Raised when Ollama takes too long to generate a response."""


class OllamaResponseError(OllamaServiceError):
    """Raised when Ollama returns an unexpected error or malformed response."""


def _is_model_installed(configured_model: str, installed_models: list[str]) -> bool:
    """Check whether the configured model matches any locally installed model tag."""
    if configured_model in installed_models:
        return True
    # Treat "llama3.2" as matching "llama3.2:latest"
    if ":" not in configured_model and f"{configured_model}:latest" in installed_models:
        return True
    return False


def check_ollama_status(timeout: float = 3.0) -> dict:
    """Check whether Ollama is running and whether the configured model is installed."""
    url = f"{settings.OLLAMA_BASE_URL}/api/tags"
    configured_model = settings.OLLAMA_MODEL

    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.get(url)
            response.raise_for_status()
            payload = response.json()
    except (httpx.ConnectError, httpx.NetworkError, httpx.TimeoutException):
        return {
            "available": False,
            "base_url": settings.OLLAMA_BASE_URL,
            "configured_model": configured_model,
            "model_available": False,
            "installed_models": [],
            "message": (
                f"Ollama is not running or unreachable at {settings.OLLAMA_BASE_URL}. "
                "Start it with 'ollama serve' or install it first."
            ),
        }
    except (httpx.HTTPStatusError, ValueError) as exc:
        return {
            "available": False,
            "base_url": settings.OLLAMA_BASE_URL,
            "configured_model": configured_model,
            "model_available": False,
            "installed_models": [],
            "message": f"Ollama returned an unexpected response: {exc}",
        }

    models_data = payload.get("models", []) if isinstance(payload, dict) else []
    installed_models = [
        item.get("name", "")
        for item in models_data
        if isinstance(item, dict) and item.get("name")
    ]
    model_available = _is_model_installed(configured_model, installed_models)

    if model_available:
        message = f"Ollama is running and model '{configured_model}' is ready."
    else:
        message = (
            f"Ollama is running, but model '{configured_model}' is not installed. "
            f"Download it with: ollama pull {configured_model}"
        )

    return {
        "available": True,
        "base_url": settings.OLLAMA_BASE_URL,
        "configured_model": configured_model,
        "model_available": model_available,
        "installed_models": installed_models,
        "message": message,
    }


def ask_ollama(question: str, model: str | None = None) -> str:
    """Send a question to the local Ollama /api/generate endpoint and return the answer text."""
    selected_model = model or settings.OLLAMA_MODEL
    url = f"{settings.OLLAMA_BASE_URL}/api/generate"
    request_body = {
        "model": selected_model,
        "prompt": question,
        "stream": False,
    }

    try:
        with httpx.Client(timeout=settings.OLLAMA_TIMEOUT_SECONDS) as client:
            response = client.post(url, json=request_body)
    except (httpx.ConnectError, httpx.NetworkError) as exc:
        logger.warning("Cannot connect to Ollama at %s: %s", settings.OLLAMA_BASE_URL, exc)
        raise OllamaConnectionError(
            f"Could not connect to Ollama at {settings.OLLAMA_BASE_URL}. "
            "Make sure Ollama is installed and running (run 'ollama serve')."
        ) from exc
    except httpx.TimeoutException as exc:
        logger.warning("Ollama request timed out after %ss.", settings.OLLAMA_TIMEOUT_SECONDS)
        raise OllamaTimeoutError(
            f"Ollama did not respond within {settings.OLLAMA_TIMEOUT_SECONDS} seconds. "
            "Try a smaller model (e.g., llama3.2:1b) or increase OLLAMA_TIMEOUT_SECONDS."
        ) from exc
    except httpx.HTTPError as exc:
        logger.error("Unexpected HTTP error talking to Ollama: %s", exc)
        raise OllamaResponseError(f"Failed to communicate with Ollama: {exc}") from exc

    if response.status_code == 404:
        raise OllamaModelNotFoundError(
            f"Model '{selected_model}' is not available in Ollama. "
            f"Download it with: ollama pull {selected_model}"
        )

    if response.status_code >= 400:
        detail = response.text.strip()
        if "not found" in detail.lower():
            raise OllamaModelNotFoundError(
                f"Model '{selected_model}' is not available in Ollama. "
                f"Download it with: ollama pull {selected_model}"
            )
        raise OllamaResponseError(
            f"Ollama returned HTTP {response.status_code}: {detail or 'Unknown error'}"
        )

    try:
        data = response.json()
    except ValueError as exc:
        raise OllamaResponseError("Ollama returned invalid JSON.") from exc

    answer = data.get("response") if isinstance(data, dict) else None
    if not isinstance(answer, str) or not answer.strip():
        raise OllamaResponseError("Ollama returned an empty answer.")

    return answer.strip()
