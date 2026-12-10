"""Driver de MySQL/MariaDB.

Django busca el módulo ``MySQLdb``. Si el equipo tiene ``mysqlclient`` instalado
se usa ese (es el driver oficial). Si no, usamos **PyMySQL**, que es Python puro:
se instala con ``pip`` en Windows y en Arch sin compilar nada.

PyMySQL se hace pasar por ``MySQLdb`` con ``install_as_MySQLdb()``. Django 5.2
revisa que la versión de ``MySQLdb`` sea 2.2.1 o mayor, y PyMySQL informa una
versión antigua por compatibilidad, así que le indicamos la versión mínima que
Django espera. Es la forma documentada por PyMySQL de usarlo con Django.
"""

try:
    import MySQLdb  # noqa: F401  (mysqlclient, si está instalado)
except ImportError:
    try:
        import pymysql

        pymysql.version_info = (2, 2, 1, "final", 0)
        pymysql.install_as_MySQLdb()
    except ImportError:
        # Sin ningún driver: solo sirve con DB_ENGINE=sqlite (ver settings.py).
        pass
