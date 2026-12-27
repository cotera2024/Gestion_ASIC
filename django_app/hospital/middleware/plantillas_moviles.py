from django.conf import settings
from django.utils.cache import patch_vary_headers
from django.utils.deprecation import MiddlewareMixin


def es_telefono(request):
    if not getattr(settings, 'ASIC_ONLINE', True) and not getattr(settings, 'ASIC_MULTIUSER', True):
        return False

    is_mobile = False
    if hasattr(request, 'user_agent'):
        is_mobile = bool(request.user_agent.is_mobile or request.user_agent.is_tablet)

    sec_mobile = request.headers.get('sec-ch-ua-mobile')
    if sec_mobile == '?1':
        is_mobile = True

    cookie_mobile = request.COOKIES.get('is_mobile_device')
    if cookie_mobile == '1':
        is_mobile = True
    elif cookie_mobile == '0':
        is_mobile = False

    if not is_mobile and 'HTTP_USER_AGENT' in request.META:
        ua = request.META.get('HTTP_USER_AGENT', '').lower()
        if any(term in ua for term in ['mobile', 'android', 'iphone', 'ipod', 'ipad', 'phone', 'tablet']):
            is_mobile = True
    return is_mobile


# en telefonos el responsive es horrible asi q mejor intercepto los headers del navegador y mando a plantillas de pc o mobile asi cada quien tiene su plantilla nativa bien adaptada y es mas facil de mantener al menos para mi
class MobileTemplateMiddleware(MiddlewareMixin):
    def process_request(self, request):
        is_mobile = es_telefono(request)
        request.es_telefono = is_mobile
        request.is_mobile = is_mobile
        return None

    def process_template_response(self, request, response):
        online = getattr(settings, 'ASIC_ONLINE', True)
        multiuser = getattr(settings, 'ASIC_MULTIUSER', True)
        if not online and not multiuser:
            return response

        is_mobile = es_telefono(request)

        request.es_telefono = is_mobile
        request.is_mobile = is_mobile

        if is_mobile:
            orig = response.template_name
            tlist = [orig] if isinstance(orig, str) else list(orig)
            new_list = []
            for t in tlist:
                if t.startswith('pc/'):
                    new_list.append(f"mobile/{t[3:]}")
                elif not t.startswith('mobile/'):
                    new_list.append(f"mobile/{t}")
                new_list.append(t)
            seen = set()
            response.template_name = [x for x in new_list if not (x in seen or seen.add(x))]

        patch_vary_headers(response, ['User-Agent', 'Sec-CH-UA-Mobile', 'Cookie'])
        return response
