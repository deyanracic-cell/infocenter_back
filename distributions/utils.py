import base64
import io
import logging
import re
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from io import BytesIO
from typing import Optional
from urllib.parse import unquote
from uuid import uuid4

import boto3
import lxml.html as LH
from PIL import Image
from django.conf import settings
from django.contrib.staticfiles import finders
from django.core.files.base import ContentFile
from django.core.mail import EmailMultiAlternatives
from django.core.mail import get_connection

logger = logging.getLogger(__name__)


def get_path_from_url(url):
    endpoint_pattern = u'^https?://[^/]+/(?:bucket/)?|^/'
    return unquote(re.sub(endpoint_pattern, '', url))


def proxy_adapter(url, static=False):
    url = unquote(url)
    if static:
        url = f'{settings.AWS_STATIC_URL}{get_path_from_url(url)}'
    if settings.NEED_PROXY:
        url = f'{settings.FRONT_HOST}{settings.PROXY_PREFIX}/{get_path_from_url(url)}'
    return url


def make_absolut(url):
    url = unquote(url)
    url = f'{settings.FRONT_HOST}/{get_path_from_url(url)}'
    return url


class EmailSend:
    def __init__(
            self,
            to: list,
            subject: str,
            content_text: str = '',
            content_html: str = '',
            attachments: Optional[list] = None,
            inlines: Optional[list] = None,
            bcc: list = None,
            service_messages=True
    ):
        self.to = to
        self.bcc = bcc
        self.subject = subject
        self.content_text = content_text
        self.content_html = content_html
        self.attachments = attachments
        self.inlines = inlines
        self.service_messages = service_messages

    def get_to(self) -> list:
        return self.to

    def get_bcc(self) -> list:
        return self.bcc or []

    def get_from(self) -> str:
        if self.service_messages:
            return settings.EMAIL_2_FROM
        return settings.EMAIL_FROM

    def get_attachments(self) -> list:
        attachments = self.attachments or []
        return attachments

    def get_inlines(self) -> list:
        return self.inlines or []

    def get_subject(self) -> str:
        return self.subject

    def get_content_text(self) -> str:
        return self.content_text

    def get_content_html(self) -> str:
        return self.content_html

    def get_mimetype(self, file):
        mimetype_map = {
            'pdf': 'application/pdf',
            'png': 'image/png',
            'jpg': 'image/jpg',
            'bmp': 'image/bmp',
            'svg': 'image/svg+xml',
            'csv': 'text/csv',
            'css': 'text/css',
        }
        file_extension = file.name.split('.')[-1]
        return mimetype_map.get(file_extension, 'text/csv')

    def get_base_name(self, path: str) -> str:
        return path.split('/')[-1]

    def _get_connector(self):
        config_map = {
            settings.EMAIL_2_FROM: {
                "host": settings.EMAIL_2_HOST,
                "username": settings.EMAIL_2_HOST_USER,
                "password": settings.EMAIL_2_HOST_PASSWORD,
                "port": settings.EMAIL_2_PORT,
                "use_tls": settings.EMAIL_2_USE_TLS,
                "use_ssl": settings.EMAIL_2_USE_SSL
            }
        }
        config = config_map.get(self.get_from())
        if config:
            return get_connection(**config)
        return get_connection(fail_silently=True)

    def run(self) -> None:
        msg = EmailMultiAlternatives(
            subject=self.get_subject(),
            body=self.get_content_text(),
            from_email=self.get_from(),
            to=self.get_to(),
            bcc=self.get_bcc(),
            connection=self._get_connector()
        )
        msg.attach_alternative(self.get_content_html(), "text/html")
        related = MIMEMultipart('related')
        for attach in self.get_attachments():
            msg.attach(self.get_base_name(attach.name), attach.read(), self.get_mimetype(attach))
        if self.inlines:
            for inline_file in self.get_inlines():
                if inline_file.name.endswith('.svg'):
                    mime_image = MIMEImage(inline_file.read(), _subtype="svg+xml")
                else:
                    mime_image = MIMEImage(inline_file.read())
                mime_image.add_header('Content-ID', f'<{inline_file.name}>')
                mime_image.add_header('Content-Disposition', 'inline')
                related.attach(mime_image)
        msg.attach(related)
        try:
            if not settings.TESTING:
                msg.send()
        except Exception as ex:
            logger.exception(ex)


class FileConverter:
    prefix = settings.AWS_LOCATION

    def __init__(self, path):
        self.path = path

    def get_file_data_from_s3(self):
        s3 = boto3.resource('s3', endpoint_url=settings.AWS_S3_ENDPOINT_URL)
        key = f"{self.prefix}/{self.path}"
        bucket = s3.Bucket(settings.AWS_STORAGE_BUCKET_NAME)
        file = bucket.Object(key).get()['Body']
        data = file.read()
        return data

    def get_file_data_from_local_storage(self):
        file_path = finders.find(self.path)
        try:
            with open(file_path, 'rb') as file:
                data = file.read()
        except Exception as ex:
            logger.exception(ex)
        return data

    def get_data(self):
        if settings.IS_AWS:
            data = self.get_file_data_from_s3()
        else:
            data = self.get_file_data_from_local_storage()
        return data

    def to_base(self):
        data_base64 = ''
        data = self.get_data()
        if data:
            data_base64 = base64.b64encode(data)  # encode to base64 (bytes)
            data_base64 = data_base64.decode()  # convert bytes to string
        return data_base64


class ContentTools:
    endpoint_pattern = u'^https?://[^/]+/|^/'

    def __init__(self, content: str):
        self.content = content

    def get_path(self, url):
        return get_path_from_url(url)

    def get_file_data_from_s3(self, url):
        s3 = boto3.resource('s3', endpoint_url=settings.AWS_S3_ENDPOINT_URL)
        key = self.get_path(url)
        bucket = s3.Bucket(settings.AWS_STORAGE_BUCKET_NAME)
        file = bucket.Object(key).get()['Body']
        data = file.read()
        return data

    def get_file_data_from_local_storage(self, path):
        file_path = finders.find(path)
        data = None
        try:
            with open(file_path, 'rb') as file:
                data = file.read()
        except Exception as ex:
            logger.exception(ex)
        return data

    def is_s3(self, url):
        return bool(re.search(self.endpoint_pattern, url))

    def get_file_name(self, url):
        filename = unquote(self.get_path(url).split('/')[-1])
        format = filename.split('.')[-1]
        return f"{uuid4().hex}.{format}"

    def get_cid_link(self, file_name):
        return f"cid:{file_name}"

    def is_related(self, url):
        return bool(re.search(u'^/+', url))

    def replace_to_cid(self):
        links_map = dict()
        root = LH.fromstring(self.content)
        for el in root.iter('img'):
            size = (el.attrib.get('width'), el.attrib.get('height'))
            url = unquote(el.attrib['src'])
            if not re.search('^cid:', url, re.IGNORECASE):
                file_name = self.get_file_name(url)
                el.attrib['src'] = self.get_cid_link(file_name)
                links_map[file_name] = (url, size)
        content = LH.tostring(root).decode()
        return content, links_map

    def get_new_size(self, width, height):
        max_width, max_height = settings.MAX_IMAGE_SIZE
        ratio = min(max_width / width, max_height / height)
        if ratio < 1:
            width = width * ratio
            height = height * ratio
        return width, height

    def resize_images(self, data, size):
        """
        Resize image method.
        :param data: bytes
        :param size: (width, height)
        :returns: bytes
        """

        img = Image.open(io.BytesIO(data))
        width, height = size
        if not width or not height:
            width, height = self.get_new_size(*img.size)

        width, height = int(float(width)), int(float(height))
        new_img = img.resize((width, height), Image.ANTIALIAS)
        buffer = BytesIO()
        new_img.save(fp=buffer, format=img.format)
        return buffer.getvalue()

    def is_svg(self, url):
        flag = False
        format: str = url.split('.')[-1]
        if format.lower() == 'svg':
            flag = True
        return flag

    def inline_files(self, resize=True):
        inline_files = []
        content, links_map = self.replace_to_cid()

        for file_name, info in links_map.items():
            url, size = info
            try:
                if self.is_s3(url):
                    data = self.get_file_data_from_s3(url)
                else:
                    path = self.get_path(url)
                    data = self.get_file_data_from_local_storage(path)
            except Exception as ex:
                logger.exception(ex)
            else:
                if resize and not self.is_svg(url):
                    try:
                        data = self.resize_images(data, size)
                    except Exception as ex:
                        print(url, size)
                        raise Exception(ex)
                inline_files.append(ContentFile(data, name=file_name))
        return content, inline_files

    def get_absolute_link(self, url):
        path = self.get_path(url)
        return f"{settings.FRONT_HOST}{settings.PROXY_PREFIX}/{path}"

    def replace_to_absolute(self):
        root = LH.fromstring(self.content)
        for el in root.iter('img'):
            url = unquote(el.attrib['src'])
            if self.is_related(url):
                el.attrib['src'] = self.get_absolute_link(url)
        content = LH.tostring(root).decode()
        return content

    def replace_video_to_link(self):
        root = LH.fromstring(self.content)
        for el in root.iter('video'):
            url = unquote(el.attrib['src'])
            el.tag = "a"
            for key in el.attrib.keys():
                el.attrib.pop(key, None)
            el.attrib['href'] = url
            el.text = url
        content = LH.tostring(root).decode()
        return content


class FileLoader:

    endpoint_pattern = u'^https?://[^/]+/|^/'

    def __init__(self, url) -> None:
        super().__init__()
        self.url = url

    def is_s3(self, url):
        return bool(re.search(self.endpoint_pattern, url))

    def get_path(self, url):
        return get_path_from_url(url)

    def get_file_data_from_s3(self, key):
        s3 = boto3.resource('s3', endpoint_url=settings.AWS_S3_ENDPOINT_URL)
        bucket = s3.Bucket(settings.AWS_STORAGE_BUCKET_NAME)
        file = bucket.Object(key).get()['Body']
        data = file.read()
        return data

    def get_file_data_from_local_storage(self, path):
        file_path = finders.find(path)
        data = None
        try:
            with open(file_path, 'rb') as file:
                data = file.read()
        except Exception as ex:
            logger.exception(ex)
        return data

    def get_data(self):
        path = self.get_path(self.url)
        if self.is_s3(self.url):
            data = self.get_file_data_from_s3(path)
        else:

            data = self.get_file_data_from_local_storage(path)
        return io.BytesIO(data)
