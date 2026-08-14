import os
import sys
from unittest.mock import Mock, patch

from google.genai import types

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import app


def test_generate_copy_retries_with_fallback_model_on_404():
    mock_client_1 = Mock()
    mock_client_1.models.generate_content.side_effect = Exception("404 NOT_FOUND")

    mock_client_2 = Mock()
    mock_client_2.models.generate_content.return_value = types.GenerateContentResponse(
        text="Generated marketing copy"
    )

    with patch.object(app, "GEMINI_API_KEY", "test-key"), patch.object(
        app,
        "GEMINI_MODEL_CANDIDATES",
        ["gemini-2.0-flash", "gemini-1.5-flash"],
    ), patch.object(app.genai, "Client", side_effect=[mock_client_1, mock_client_2]):
        result = app.generate_copy("prompt text", app.build_generation_config(0.7, 0.9))

    assert result == "Generated marketing copy"
    assert app.genai.Client.call_count == 2
