import hashlib

from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
import certifi

from hospital.carga_diferida import Diferido


requests = Diferido("requests")


def nominatim_proxy(request):
    query = request.GET.get('q', '').strip()
    countrycodes = request.GET.get('countrycodes', 've').strip()
    if not query:
        return JsonResponse([], safe=False)

    cache_key = f"nom_geo_{hashlib.md5(f'{query.lower()}_{countrycodes}'.encode(), usedforsecurity=False).hexdigest()}"
    cached_res = cache.get(cache_key)
    if cached_res is not None:
        return JsonResponse(cached_res, safe=False)

    rate_key = "nominatim_rate_lock"
    if not cache.add(rate_key, "1", timeout=1):
        return JsonResponse([], safe=False)

    url = f"https://nominatim.openstreetmap.org/search?format=json&q={requests.utils.quote(query)}&limit=1"
    if countrycodes:
        url += f"&countrycodes={countrycodes}"

    user_agent = getattr(settings, 'NOMINATIM_USER_AGENT', 'SistemaASIC/1.0 (soporte@localhost)')
    headers = {'User-Agent': user_agent}

    try:
        resp = requests.get(url, headers=headers, timeout=6, verify=certifi.where())
        if resp.status_code == 200:
            data = resp.json()
            cache.set(cache_key, data, timeout=604800)
            return JsonResponse(data, safe=False)
        return JsonResponse([], safe=False)
    except Exception:
        return JsonResponse([], safe=False)
