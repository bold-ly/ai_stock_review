import json
import akshare as ak

df = ak.stock_info_a_code_name()
active = set(df['code'].tolist())

deleted = []
for line in open('scratch/ChainKnowledgeGraph/data/company.json', encoding='utf-8'):
    if not line.strip(): continue
    d = json.loads(line)
    code = d.get('code', '').strip()
    name = d.get('name', '').strip()
    if code:
        clean_code = code.split('.')[0]
        if clean_code not in active:
            deleted.append((clean_code, name))

with open('scratch/deleted_companies_sample.txt', 'w', encoding='utf-8') as f:
    f.write(f'Total deleted found in JSON: {len(deleted)}\n')
    f.write('Sample of deleted companies:\n')
    for c, n in deleted[:50]:
        f.write(f'{c} - {n}\n')
