import requests
from datetime import datetime
import json
import os
from urllib.parse import urljoin
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.common.by import By
# response=requests.get(f'https://whois.inet.vn/api/whois/domainspecify/{domain}')
# time.sleep(1)
# data=response.json()
# info={
#     'Registrant':data['registrantName'],
#     'Registrar':data['registrar'],
#     'CreationDate':data['creationDate'],
#     'ExpireDate':data['expirationDate'],
#     'DNSSEC':data['DNSSEC']
# }
# print(info)
def normalize_url(url: str) -> str:
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url
def extractMeta(value):
    try:
        key=driver.find_element(By.CSS_SELECTOR,f"meta[name='{value}']")
        key_content=key.get_attribute('content')
    except NoSuchElementException:
        key_content=""
    finally:
        return key_content    
def get_text(driver):
    desc_content=extractMeta('description')
    key_content=extractMeta('keywords')
    robot_content=extractMeta('robots')
    language=driver.find_element(By.XPATH,'//html').get_attribute('lang')
    result={
        'Title':driver.title,
        'Description':desc_content,
        'Robots':robot_content,
        'Keywords':key_content,
        'Language':language,
        'Paragraph':[],
        'Links':[],
        'Heading':[],
        'Image':[],
    }
    p_data=driver.find_elements(By.TAG_NAME,"p")
    for el in p_data:
        text=el.text.strip()
        if text:
            result['Paragraph'].append(text)
    link_data=driver.find_elements(By.TAG_NAME,'a')
    for el in link_data:
        text=el.text.strip()
        if text:
            result['Links'].append(text)
    tag=["h1","h2","h3","h4","h5","h6"]
    for t in tag:
        t_data=driver.find_elements(By.TAG_NAME,t)
        for el in t_data:
            text=el.text.strip()
            if text:           
               result['Heading'].append({
                   'Level':t,
                   'Text':text
               })              
    # path=os.path.join(f'scrap_{domain}_{now}','text.json')
    # with open(path,'w',encoding='utf-8') as file:
    #     json.dump(result,file,indent=2,ensure_ascii=False)
    return result    
def get_img(driver,saved_file,perfect_url):
    img_data=driver.find_elements(By.TAG_NAME,'img')
    url=set()
    img_info=[]
    img_path=os.path.join(saved_file,'img_files')
    os.makedirs(img_path,exist_ok=True)        
    for i,e in enumerate(img_data,start=1):      
        link=e.get_attribute('src') or ""
        alt=e.get_attribute('alt') or ""
        if not link or link in url or link.startswith("data:image"):
            continue
        url.add(link)   
        abs_url=urljoin(perfect_url,link)

        try:
            img_response = requests.get(abs_url)
            img_response.raise_for_status()
            fname=f'image_{i}.jpg'
            path=os.path.join(img_path,fname)
            with open(path, "wb") as img_file:
                img_file.write(img_response.content)
            img_info.append({
                        'index':i,
                        'url':abs_url,
                        'alt':alt,
                        'file name':fname
            })
        except Exception as e:
            print(f"Có lỗi xảy ra khi tải ảnh: {e}")
        except requests.exceptions.HTTPError as h:
            print(f"Lỗi http: {h}")
    return img_info 
def get_report(content,saved_file):
    path=os.path.join(saved_file,'content.json')
    with open(path,'w+',encoding='utf-8') as file:
        json.dump(content,file,indent=2,ensure_ascii=False)
#Tạo driver
opts=Options()
opts.add_argument("--headless")
opts.add_argument("--no-sandbox")
opts.add_argument("--disable-dev-shm-usage")
opts.add_argument("--disable-gpu")
opts.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
driver=webdriver.Chrome(options=opts)
domain='chinhphu.vn'
driver.get(f"https://{domain}")
#Tạo file
now= datetime.now().strftime("%Y%m%d_%H%M%S")
saved_file=f'scrap_{domain}_{now}'
os.makedirs(saved_file,exist_ok=True)
#Bắt đầu scrap
perfect_url=normalize_url(domain)
content=get_text(driver)
img=get_img(driver,saved_file,perfect_url)
content['Image']=img
get_report(content,saved_file)
driver.quit()

print('Scrap success')    

