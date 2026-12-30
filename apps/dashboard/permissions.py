from django.http import JsonResponse


def is_staff_user(request):
    return bool(request.user.is_authenticated and request.user.is_staff)


def staff_error(request):
    if is_staff_user(request):
        return None
    return JsonResponse({"error": "Staff login required."}, status=403)


def login_error(request):
    if request.user.is_authenticated:
        return None
    return JsonResponse({"error": "Login required."}, status=403)
