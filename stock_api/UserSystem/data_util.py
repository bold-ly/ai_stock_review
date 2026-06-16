import json
from decimal import Decimal

import arrow

from read_excel import Read_Excel

from pg_util import Postgresql
from mysql_util import mysql

from my_config import TZ,DB_HOST,DB_DB,DB_USER,DB_PWD,\
    DB_HOST_MYSQL,DB_DB_MYSQL,DB_USER_MYSQL,DB_PWD_MYSQL

def get_pg_obj(host=DB_HOST,db=DB_DB,user=DB_USER,pwd=DB_PWD):
    if not host:
        return None
    pg_obj = Postgresql(host,db,user,pwd)
    return pg_obj

def get_mysql_obj():
    mysql_obj = mysql(DB_HOST_MYSQL,DB_DB_MYSQL,DB_USER_MYSQL,DB_PWD_MYSQL)
    return mysql_obj

pg_obj = get_pg_obj()

try:
    mysql_obj = get_mysql_obj()
except Exception as e:
    print(f"Error connecting to MySQL: {e}")
    mysql_obj = None

def get_sample_txs(file_name='sample_txs.xlsx'):
    r = Read_Excel(file_name=file_name)()
    return r

def get_time_now(str_format=False):
    time_now = arrow.utcnow().to(TZ)
    if str_format:
        time_now = time_now.format('YYYY-MM-DD HH:mm:ss')
    return time_now

def format_time(time_at):
    return arrow.get(time_at).to(TZ).format('YYYY-MM-DD HH:mm:ss')

def get_time_today():
    return arrow.utcnow().to(TZ).format('YYYY-MM-DD')

def fromat_decimal(v,sample="0.00"):
    return Decimal(v).quantize(Decimal(sample))

def read_json_file(file_path):
    try:
        with open(file_path, 'r') as file:
            data = json.load(file)
        return data
    except FileNotFoundError:
        print(f"File not found: {file_path}")
        return None
    except json.JSONDecodeError:
        print(f"Error decoding JSON in file: {file_path}")
        return None

def write_json_file(data, file_path):
    try:
        with open(file_path, 'w') as file:
            json.dump(data, file, indent=4)
        print(f"Data successfully written to {file_path}")
    except Exception as e:
        print(f"Error writing JSON to file: {e}")

def create_pg_user(user_dict):
    res = pg_obj.insert('partner',user_dict)
    return res

def get_pg_user(name):
    res = {}
    res_pg = pg_obj.query(f"select * from partner where name='{name}'")
    if res_pg:
        res = res_pg[0]
    return res

