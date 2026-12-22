from django.http import JsonResponse
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

from ai_services.exceptions import AIServiceError


def error_body(code, message, details=None):
    return {"error": {"code": code, "message": message, "details": details or {}}}


def api_exception_handler(exc, context):
    """Give every error raised inside an API view the same JSON shape."""
    if isinstance(exc, AIServiceError):
        return Response(error_body(exc.code, exc.message), status=exc.status_code)

    response = exception_handler(exc, context)
    if response is None:
        # Not an expected API error. Django logs it and calls server_error below.
        return None

    if isinstance(exc, ValidationError):
        details = response.data
        if isinstance(details, list):
            details = {"non_field_errors": details}
        response.data = error_body("validation_error", "Some fields are invalid.", details)
        return response

    detail = response.data["detail"]
    code = response.data.get("code", detail.code)
    response.data = error_body(str(code), str(detail))
    return response


def not_found(request, exception):
    """Used for URLs that match no route."""
    return JsonResponse(error_body("not_found", "This URL does not exist."), status=404)


def server_error(request):
    """Used for unexpected crashes. Never reveals internal details."""
    return JsonResponse(error_body("server_error", "Something went wrong."), status=500)