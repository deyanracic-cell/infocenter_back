from tempfile import NamedTemporaryFile
from urllib.parse import unquote

import django
from bs4 import BeautifulSoup
from django.conf import settings
from django.template import loader
from django.template.context import Context, RequestContext
from django.utils.encoding import smart_str
from wkhtmltopdf.utils import make_absolute_paths
from wkhtmltopdf.utils import wkhtmltopdf as wkhtmltopdf_base


def remove_quote(content, features="lxml"):
    soup = BeautifulSoup(content, features=features)
    for el in soup.findAll('a'):
        if el.get('href'):
            el['href'] = unquote(el['href'])
    return str(soup)


def render_to_temporary_file(template, context, request=None, mode='w+b',
                             bufsize=-1, suffix='.html', prefix='tmp',
                             dir=None, delete=True):
    try:
        render = template.render
    except AttributeError:
        content = loader.render_to_string(template, context)
    else:
        if django.VERSION < (1, 8):
            # If using a version of Django prior to 1.8, ensure ``context`` is an
            # instance of ``Context``
            if not isinstance(context, Context):
                if request:
                    context = RequestContext(request, context)
                else:
                    context = Context(context)
            # Handle error when ``request`` is None
            content = render(context)
        else:
            content = render(context, request)
    content = remove_quote(content)
    content = smart_str(content)
    content = make_absolute_paths(content)

    try:
        # Python3 has 'buffering' arg instead of 'bufsize'
        tempfile = NamedTemporaryFile(mode=mode, buffering=bufsize,
                                      suffix=suffix, prefix=prefix,
                                      dir=dir, delete=delete)
    except TypeError:
        tempfile = NamedTemporaryFile(mode=mode, bufsize=bufsize,
                                      suffix=suffix, prefix=prefix,
                                      dir=dir, delete=delete)

    try:
        tempfile.write(content.encode('utf-8'))
        tempfile.flush()
        return tempfile
    except Exception:
        # Clean-up tempfile if an Exception is raised.
        tempfile.close()
        raise


class RenderedFile(object):
    """
    Create a temporary file resource of the rendered template with context.
    The filename will be used for later conversion to PDF.
    """
    temporary_file = None
    filename = ''

    def __init__(self, template, context, request=None):
        debug = getattr(settings, 'WKHTMLTOPDF_DEBUG', settings.DEBUG)

        self.temporary_file = render_to_temporary_file(
            template=template,
            context=context,
            request=request,
            prefix='wkhtmltopdf', suffix='.html',
            delete=(not debug)
        )
        self.filename = self.temporary_file.name

    def __del__(self):
        # Always close the temporary_file on object destruction.
        if self.temporary_file is not None:
            self.temporary_file.close()


def get_toc_params(kwargs):
    toc_keys = [
        'xsl-style-sheet'
    ]
    params = ['toc']
    for key in toc_keys:
        if key in kwargs:
            value = kwargs.pop(key)
            param = f'--{key}'
            params.extend([param, value])
    return params


def wkhtmltopdf(pages, output=None, **kwargs):
    has_toc = kwargs.pop('has_toc', False)
    has_cover = kwargs.get('has_cover', False)
    # Adding 'cover' option to add cover_file to the pdf to generate.
    toc_with_params = get_toc_params(kwargs)
    if has_toc and has_cover:
        pages[1:1] = toc_with_params
    elif has_toc:
        pages[0:0] = toc_with_params
    return wkhtmltopdf_base(pages=pages, output=output, **kwargs)


def convert_to_pdf(filename, header_filename=None, footer_filename=None, cmd_options=None, cover_filename=None):
    # Clobber header_html and footer_html only if filenames are
    # provided. These keys may be in self.cmd_options as hardcoded
    # static files.
    # The argument `filename` may be a string or a list. However, wkhtmltopdf
    # will coerce it into a list if a string is passed.
    cmd_options = cmd_options if cmd_options else {}
    if cover_filename:
        pages = [cover_filename, filename]
        cmd_options['has_cover'] = True
    else:
        pages = [filename]

    if header_filename is not None:
        cmd_options['header_html'] = header_filename
    if footer_filename is not None:
        cmd_options['footer_html'] = footer_filename
    return wkhtmltopdf(pages=pages, **cmd_options)


def render_pdf_from_template(
        input_template,
        header_template,
        footer_template,
        context,
        request=None,
        cmd_options=None,
        cover_template=None):
    # For basic usage. Performs all the actions necessary to create a single
    # page PDF from a single template and context.
    cmd_options = cmd_options if cmd_options else {}

    header_filename = footer_filename = None

    # Main content.
    input_file = RenderedFile(
        template=input_template,
        context=context,
        request=request
    )

    # Optional. For header template argument.
    if header_template:
        header_file = RenderedFile(
            template=header_template,
            context=context,
            request=request
        )
        header_filename = header_file.filename

    # Optional. For footer template argument.
    if footer_template:
        footer_file = RenderedFile(
            template=footer_template,
            context=context,
            request=request
        )
        footer_filename = footer_file.filename
    cover = None
    if cover_template:
        cover = RenderedFile(
            template=cover_template,
            context=context,
            request=request
        )

    return convert_to_pdf(filename=input_file.filename,
                          header_filename=header_filename,
                          footer_filename=footer_filename,
                          cmd_options=cmd_options,
                          cover_filename=cover.filename if cover else None)
