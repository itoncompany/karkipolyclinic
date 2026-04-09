from django.shortcuts import redirect
from django.utils.http import urlencode


class AuthModalRedirectMiddleware:
    """
    Intercepts login_required redirects (302 to /auth/*/login/?next=...)
    and redirects to /?auth=login&next=...&role=... instead,
    so the popup modal opens on any page.
    """

    LOGIN_URL_ROLE_MAP = {
        '/auth/patient/login/': 'patient',
        '/auth/doctor/login/': 'doctor',
        '/auth/pharmacist/login/': 'pharmacist',
        '/auth/admin/login/': 'admin',
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        if response.status_code == 302 and not request.user.is_authenticated:
            location = response.get('Location', '')
            for login_path, role in self.LOGIN_URL_ROLE_MAP.items():
                if location.startswith(login_path):
                    # Extract the ?next= value
                    next_url = request.get_full_path()
                    params = {'auth': 'login', 'role': role, 'next': next_url}
                    return redirect(f'/?{urlencode(params)}')

        return response
