class AIServiceError(Exception):
    code = "ai_unavailable"
    message = "The ai service is unavailable. Try again later."
    status_code = 503

class AIUnavailable(AIServiceError):
    pass

class AIInvalidResponse(AIServiceError):
    code = "ai_invalid_response"
    message = "The AI service returned an unusable answer. Try again."
    status_code = 502

class AIRateLimited(AIServiceError):
    code = "ai_rate_limited"
    message = "The ai service is busy. Try again shortly."

    def __init__(self, retry_after):
        super().__init__(f"Rate limited for {retry_after} seconds")
        self.retry_after = retry_after


