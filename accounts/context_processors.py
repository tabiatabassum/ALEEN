from .views import is_approved_member


def membership_context(request):
    return {
        'is_member': is_approved_member(request.user)
    }