# -*- coding: utf-8 -*-
import requests
url = 'https://www.baidu.com/s?wd=radar+control+system&rn=5'
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml',
    'Accept-Language': 'zh-CN,zh;q=0.9',
}
r = requests.get(url, headers=headers, timeout=8)
print('Status:', r.status_code)
print('Encoding from header:', r.apparent_encoding)
print('Content len:', len(r.text))
# Save to file to inspect
with open('E:\\radar-brain\\debug_baidu.html', 'w', encoding='utf-8') as f:
    f.write(r.text)
print('Saved to debug_baidu.html')
