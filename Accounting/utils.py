from django.db import connection
from django.db.utils import DatabaseError, OperationalError, ProgrammingError


ACCOUNTING_TABLES = {
    'Accounting_billingrecord',
    'Accounting_billinglineitem',
}


def accounting_tables_ready():
    try:
        with connection.cursor() as cursor:
            table_names = set(connection.introspection.table_names(cursor))
    except (DatabaseError, OperationalError, ProgrammingError):
        return False

    return ACCOUNTING_TABLES.issubset(table_names)
