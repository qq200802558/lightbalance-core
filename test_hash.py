import json
import hashlib

# 读取修改日志
with open('archive/modification_log.json', 'r', encoding='utf-8') as f:
    log = json.load(f)

stored_hash = log.get('integrity_hash', '')
print('存储的哈希:', stored_hash)

# 移除 integrity_hash 字段
log_copy = dict(log)
log_copy.pop('integrity_hash', None)

# 计算哈希
log_str = json.dumps(log_copy, ensure_ascii=False, sort_keys=True)
computed_hash = hashlib.sha256(log_str.encode('utf-8')).hexdigest()
print('计算的哈希:', computed_hash)

print('匹配:', stored_hash == computed_hash)

# 打印前1000个字符看看
print('\nJSON字符串前1000字符:')
print(repr(log_str[:1000]))
