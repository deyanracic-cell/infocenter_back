import logging
from abc import ABC, abstractmethod

import ldap
from django.conf import settings

logger = logging.getLogger(__name__)


class LdapConnector(ABC):

    def __init__(self) -> None:
        super().__init__()
        self.ad_server = settings.AD_SERVER
        self.ad_bind_user = settings.AD_BIND_USER
        self.ad_bind_pwd = settings.AD_BIND_PWD

# ldap connection
    def ad_auth(self):
        conn = ldap.initialize('ldap://' + self.ad_server)
        conn.protocol_version = 3
        conn.set_option(ldap.OPT_REFERRALS, 0)

        result = True

        try:
            conn.simple_bind_s(self.ad_bind_user, self.ad_bind_pwd)
        except ldap.INVALID_CREDENTIALS:
            return "Invalid credentials", False
        except ldap.SERVER_DOWN:
            return "Server down", False
        except ldap.LDAPError as e:
            logger.exception(e)

        return conn, result

    @abstractmethod
    def run(self):
        ...


class CheckEmail(LdapConnector):
    def __init__(self, emails: list) -> None:
        super().__init__()
        self.emails = emails
        self.ad_conn, self.result = self.ad_auth()

    def ad_filter(self):
        emails_qs = "".join([f'(mail={email})' for email in self.emails])
        email_filter = f'(|{emails_qs})'
        return f'(|(&(objectCategory=group) {email_filter}) (&(objectCategory=contact) {email_filter}))'

    def get_users_by_email(self, ad_filter):
        valid_email = set()
        result = self.ad_conn.search_s(
            'dc=x5, dc=ru',
            ldap.SCOPE_SUBTREE,
            ad_filter,
            ['mail']
        )
        if result:
            for dn, attrb in result:
                if 'mail' in attrb and attrb['mail']:
                    email = attrb['mail'][0].lower()
                    if type(email) is bytes:
                        email = email.decode()
                    valid_email.add(email)
        return list(valid_email)

    def run(self):
        valid_emails = []
        if self.result:
            valid_emails = self.get_users_by_email(self.ad_filter())

        return valid_emails


class GetPersonalInfo(LdapConnector):

    def __init__(self, email: str, fields: tuple = ()) -> None:
        super().__init__()
        self.email = email
        self.ad_conn, self.result = self.ad_auth()
        self.extend_fields: tuple = fields
        self.default_fields: tuple = (
            'mobile',
            'mail',
            'extensionattribute1',
            'extensionattribute2',
            'extensionattribute3',
            'middlename',
            'thumbnailPhoto',
            'title'
        )

    def get_fields(self) -> list:
        fields = set()
        fields.update(self.default_fields)
        fields.update(self.extend_fields)
        return list(fields)

    def ad_filter(self):
        email_filter = f'(|(mail={self.email}))'
        return f'(|(&(objectCategory=group) {email_filter}) (&(objectCategory=contact) {email_filter}))'

    def get_data(self):
        data = self.ad_conn.search_s(
            'dc=x5, dc=ru',
            ldap.SCOPE_SUBTREE,
            self.ad_filter(),
            self.get_fields()
        )
        return data

    def get_data_dict(self, item):
        try:
            return dict(
                email=''.join([i.decode() for i in item.get('mail', [])]),
                phone=''.join([i.decode() for i in item.get('mobile', [])]),
                last_name=''.join([i.decode() for i in item.get('extensionAttribute1', [])]),
                first_name=''.join([i.decode() for i in item.get('extensionAttribute2', [])]),
                middle_name=''.join([i.decode() for i in item.get('middleName', [])]),
                tn=''.join([i.decode() for i in item.get('extensionAttribute3', [])]),
                post_title=''.join([i.decode() for i in item.get('title', [])]),
                photo=item.get('thumbnailPhoto')[0] if item.get('thumbnailPhoto') else None
            )
        except Exception as ex:
            logger.info(f'item:{item}:{ex}')
            raise ex

    def run(self):
        data = self.get_data()
        if data:
            items = data[0][1]
            if not isinstance(items, dict):
                # ничего не найдено
                return
            return self.get_data_dict(items)
