import logging

from django.template import Library

from distributions.utils import FileConverter, ContentTools, proxy_adapter, make_absolut

from django.conf import settings


logger = logging.getLogger(__name__)
register = Library()


@register.filter
def get_value_in_qs(queryset, key):
    return queryset.values_list(key, flat=True)


@register.simple_tag
def convert_to_base64(path):
    return FileConverter(path).to_base()


@register.simple_tag
def join_without_none(*args):
    return ', '.join([x for x in args if x])


@register.simple_tag
def convert_src_to_absolute(content):
    return ContentTools(content).replace_to_absolute()


@register.simple_tag
def content_wrapper(content):
    content = ContentTools(content).replace_to_absolute()
    content = ContentTools(content).replace_video_to_link()
    return content


@register.simple_tag
def proxy_path(url):
    return proxy_adapter(url)


@register.simple_tag
def proxy_static(url):
    return proxy_adapter(url, static=True)


@register.simple_tag
def front_url(path):
    return f"{settings.FRONT_HOST}{path}"


@register.simple_tag
def absolut(path):
    return make_absolut(path)
