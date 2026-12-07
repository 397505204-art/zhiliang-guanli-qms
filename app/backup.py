# -*- coding: utf-8 -*-
"""备份与恢复：复制 qms.db，保留 N 份。"""
import os
import shutil
import time

import db


def do_backup():
    os.makedirs(db.BACKUP_DIR, exist_ok=True)
    if not os.path.exists(db.DB_PATH):
        db.init_db()
    name = 'qms-%s.db' % time.strftime('%Y%m%d-%H%M')
    dst = os.path.join(db.BACKUP_DIR, name)
    if os.path.exists(dst):                      # 同一分钟内多次备份，加秒避免覆盖
        name = 'qms-%s-%s.db' % (time.strftime('%Y%m%d-%H%M'), time.strftime('%S'))
        dst = os.path.join(db.BACKUP_DIR, name)
    n = 1
    while os.path.exists(dst):
        name = 'qms-%s-%s-%d.db' % (time.strftime('%Y%m%d-%H%M'), time.strftime('%S'), n)
        dst = os.path.join(db.BACKUP_DIR, name)
        n += 1
    # 用 sqlite 备份接口，保证 WAL 已落盘
    src = db.get_conn()
    try:
        out = __import__('sqlite3').connect(dst)
        with out:
            src.backup(out)
        out.close()
    finally:
        src.close()
    keep = 30
    try:
        keep = int(db.get_setting('backup_keep', '30') or 30)
    except ValueError:
        pass
    files = sorted([f for f in os.listdir(db.BACKUP_DIR) if f.startswith('qms-') and f.endswith('.db')])
    for f in files[:-keep] if len(files) > keep else []:
        try:
            os.remove(os.path.join(db.BACKUP_DIR, f))
        except OSError:
            pass
    return dst


def list_backups():
    if not os.path.isdir(db.BACKUP_DIR):
        return []
    out = []
    for f in sorted(os.listdir(db.BACKUP_DIR), reverse=True):
        if f.startswith('qms-') and f.endswith('.db'):
            p = os.path.join(db.BACKUP_DIR, f)
            out.append({'file': f, 'size': os.path.getsize(p),
                        'mtime': time.strftime('%Y-%m-%d %H:%M', time.localtime(os.path.getmtime(p)))})
    return out


def restore(filename):
    """filename 只能是 backup 目录下的文件名，防止路径穿越。"""
    filename = os.path.basename(filename or '')
    src = os.path.join(db.BACKUP_DIR, filename)
    if not os.path.exists(src):
        raise ValueError('备份文件不存在：%s' % filename)
    # 先备份当前库
    if os.path.exists(db.DB_PATH):
        do_backup()
    for suffix in ('-wal', '-shm'):
        p = db.DB_PATH + suffix
        if os.path.exists(p):
            try:
                os.remove(p)
            except OSError:
                pass
    shutil.copy2(src, db.DB_PATH)
    return True


if __name__ == '__main__':
    print(do_backup())
