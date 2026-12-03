from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def exception_handler_with_envelope(exc, context) -> Response:
    response = exception_handler(exc, context)
    if response is None:
        return response

    detail = response.data
    if isinstance(detail, dict) and isinstance(detail.get("detail"), str):
        response.data = {"error": str(detail["detail"])}
        return response

    if response.status_code == status.HTTP_400_BAD_REQUEST:
        response.data = {
            "error": "Некоректні дані. Перевірте поля запиту.",
            "details": detail,
        }
    else:
        response.data = {"error": str(detail)}
    return response
