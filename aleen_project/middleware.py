from django.conf import settings


class PortalIsolationMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):

        path = request.path_info

        if (
            path == "/aleen-admin"
            or path.startswith("/aleen-admin/")
            or path == "/aleen-management"
            or path.startswith("/aleen-management/")
        ):
            portal = "admin"

        elif (
            path == "/aleen-staff"
            or path.startswith("/aleen-staff/")
        ):
            portal = "staff"

        else:
            portal = "customer"

        cookie_map = {
            settings.SESSION_COOKIE_NAME:
                f"aleen_{portal}_session",

            settings.CSRF_COOKIE_NAME:
                settings.CSRF_COOKIE_NAME
                if portal == "customer"
                else f"aleen_{portal}_csrf",

            "messages":
                f"aleen_{portal}_messages",
        }

        original_cookies = request.COOKIES.copy()

        for default_name, portal_name in cookie_map.items():

            request.COOKIES.pop(default_name, None)

            if portal_name in original_cookies:
                request.COOKIES[default_name] = (
                    original_cookies[portal_name]
                )

        response = self.get_response(request)

        for default_name, portal_name in cookie_map.items():

            if default_name == portal_name:
                continue

            if default_name in response.cookies:

                cookie = response.cookies.pop(default_name)

                cookie.set(
                    portal_name,
                    cookie.value,
                    cookie.coded_value,
                )

                response.cookies[portal_name] = cookie

        return response