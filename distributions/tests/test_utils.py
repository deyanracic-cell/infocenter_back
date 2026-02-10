from utils.tests import CustomViewTestCase
from distributions.utils import ContentTools


class UtilsTest(CustomViewTestCase):

    def setUp(self) -> None:
        super().setUp()
        self.content_html = """
        <p><img src="https://ideal-store-s3.s3.eu-north-1.amazonaws.com/logo.png" /></p>
        """
        self.content_html_without_size = """
            <p>3242432423</p>
            <p><img src="https://ideal-store-s3.s3.amazonaws.com/media/%D0%A1%D0%BD%D0%B8%D0%BC%D0%BE%D0%BA_%D1%8D%D0%BA%D1%80%D0%B0%D0%BD%D0%B0_%D0%BE%D1%82_2023-08-24_15-42-13.png" width="340" height="191.25" /></p>
            <p>&nbsp;</p>
            <p>Test2</p>
            <p>&nbsp;</p>
            <p>&nbsp;</p>
            <p><img src="https://ideal-store-s3.s3.amazonaws.com/media/%D1%80%D1%8B%D0%B1%D0%B0.jpeg" width="340" height="312.3931623931624" /></p>
        """  # noqa

    def test_convert_image_link(self):
        """Проверка преобразования ссылок"""
        tool = ContentTools(self.content_html)
        content, links = tool.replace_to_cid()
        for key, value in links.items():
            self.assertIn(f'cid:{key}', content)

    def test_resize_inline_images(self):
        content, inline = ContentTools(self.content_html).inline_files()
        self.assertTrue(content)

    def test_resize_by_max_inline_images(self):
        content, inline = ContentTools(self.content_html_without_size).inline_files()
        self.assertTrue(content)
