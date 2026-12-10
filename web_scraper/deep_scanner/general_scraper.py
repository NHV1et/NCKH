from datetime import datetime
import os
import subprocess
import tempfile
import json,time,re
from dataclasses import dataclass, asdict
@dataclass
class GeneralFinding:
    source_tool: str         
    category: str
    severity: str | None
    url: str
    description: str
    reference: str | None
    raw_id: str | None
class ToolScraper:
    def __init__(self, url):
        self.url = url
        self.domain = url.split('//')[-1].split('/')[0]
#----------------------NUCLEI--------------------------------
    def scrape_tech(self):
      try:
        command = [
        'nuclei', '-u', self.url,
        '-j', '-silent',
        '-t', 'http/technologies',
        '-c', '30', 
        '-timeout', '5',
        '-retries', '0',
        '-severity','info'
    ]
        #command=['nuclei','-u',self.url,'-j','-silent','-t','http/technologies']
        start=time.perf_counter()
        result = subprocess.run(command, capture_output=True, text=True)
        execute_time=time.perf_counter()-start
        print(f'Thời gian chạy nuclei: {execute_time:.6f} giây')
        if result.stdout:
            techs=[]
            techs_template=set()
            for line in result.stdout.strip().split('\n'):
                if line.strip():
                    try:
                        data = json.loads(line)
                        techs_template.add(data.get('template-id'))
                        if data.get('matcher-name'):           
                            techs.append({
                                'template-id': data.get('template-id'),
                                'description': data.get('info', {}).get('description'),
                                'matcher-name': data.get('matcher-name'),
                            })
                        elif data.get('extracted-results'):
                            techs.append({
                                'template-id': data.get('template-id'),
                                'description': data.get('info', {}).get('description'),
                                'extracted-results': data.get('extracted-results'),
                            })
                       # techs.append(data.get('matcher-name')) if data.get('matcher-name') else None
                    except json.JSONDecodeError:
                        continue                              
            return techs
      except subprocess.CalledProcessError as e:
        return f"[!] Lỗi: {e.stderr}"        
    def scrape_vuln(self):
      try:
        # ssl, http/misconfiguration, http/vulnerabilities, dns, default-logins, http/exposures, cves
        #whatweb, pentest
        command = [
            'nuclei',
            '-u', self.url,
            '-j', '-silent',
            '-t', 'ssl/,http/misconfiguration/,http/exposures/',

            '-c', '30',          
            '-timeout', '5',      
            '-retries', '0',     

            '-exclude-severity', 'info',
        ]
        start=time.perf_counter()
        result = subprocess.run(command, capture_output=True, text=True)
        execute_time=time.perf_counter()-start
        print(f'Thời gian chạy nuclei: {execute_time:.6f} giây')
        if result.stdout:
            vulns=[]
            for line in result.stdout.strip().split('\n'):
                if line.strip():
                    try:
                        data = json.loads(line)
                        vulns.append({
                            'template-id': data.get('template-id'),
                            'type': data.get('type'),
                            'matcher-name': data.get('matcher-name') if data.get('matcher-name') else None,
                            'description': data.get('info', {}).get('description'),
                            'severity': data.get('info', {}).get('severity'),
                        })
                    except json.JSONDecodeError:
                        continue                              
            return vulns
      except subprocess.CalledProcessError as e:
        return f"[!] Lỗi: {e.stderr}" 
    def cve_scan(self):
        try:
            command = [
                'nuclei',
                '-u', self.url,
                '-j', '-silent',
                '-profile', 'cves',
                '-c', '30',
                '-timeout', '5',
                '-retries', '0',
                '-exclude-severity', 'info',
            ]
            start=time.perf_counter()
            result = subprocess.run(command, capture_output=True, text=True)
            execute_time=time.perf_counter()-start
            print(f'Thời gian quét cve: {execute_time:.6f} giây')
            if result.stdout:
                cves=[]
                for line in result.stdout.strip().split('\n'):
                    if line.strip():
                        try:
                            data = json.loads(line)
                            cves.append({
                                'template-id': data.get('template-id'),
                                'type': data.get('type'),
                                'matcher-name': data.get('matcher-name') if data.get('matcher-name') else None,
                                'description': data.get('info', {}).get('description'),
                                'severity': data.get('info', {}).get('severity'),
                            })
                        except json.JSONDecodeError:
                            continue                              
                return cves
        except subprocess.CalledProcessError as e:
            return f"[!] Lỗi: {e.stderr}"
    def waf_scan(self):
        try:
            command = [
                'nuclei',
                '-u', self.url,
                '-j', '-silent',
                '-t', 'http/technologies/waf-detect.yaml',
                '-timeout', '5',
                '-retries', '0',
                '-severity', 'info'
            ]
            result = subprocess.run(command, capture_output=True, text=True)
            if result.stdout:
                wafs={}
                for line in result.stdout.strip().split('\n'):
                    if line.strip():
                        try:
                            data = json.loads(line)
                            wafs['waf-name'] = data.get('matcher-name') if data.get('matcher-name') else None
                        except json.JSONDecodeError:
                            continue                              
                return wafs
            return []
        except subprocess.CalledProcessError as e:
            return f"[!] Lỗi: {e.stderr}"
#------------------------------------------------------------
    def nikto_scan(self) -> list[GeneralFinding]:
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        safe_host = self.url.replace("http://", "").replace("https://", "").replace("/", "_")
        saved_file =f"nikto_scan_{safe_host}_{timestamp}"

        command = [
            'nikto',
            '-h', self.url,
            '-Tuning', '123a',
            '-timeout', '5',
            '-maxtime', '60',
            '-Format', 'json',
            '-output', saved_file
        ]

        try:
            subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            findings = []
            with open(f"{saved_file}.json", encoding='utf-8') as f:
                data = json.load(f)
            vulns = data[0].get('vulnerabilities', [])
            for v in vulns:
                msg = v.get('msg', '')
                findings.append(GeneralFinding(
                    source_tool='nikto',
                    category=self.classify_nikto(msg),
                    severity=self.severity_from_nikto(msg),
                    url=f"{self.domain}{v.get('url', '/')}",
                    description=msg,
                    reference=v.get('references') or None,
                    raw_id=str(v.get('id', '')),
                ))
        except (json.JSONDecodeError, FileNotFoundError) as e:
            print(f"Error: Unable to parse Nikto output: {e}")
        finally:
            if os.path.exists(saved_file):
                os.unlink(saved_file)
        return findings
    def classify_nikto(self,msg: str) -> str:
        msg_lower = msg.lower()
        if 'header' in msg_lower and ('missing' in msg_lower or 'suggested' in msg_lower):
            return 'missing_security_header'
        if 'uncommon header' in msg_lower:
            return 'info_disclosure'
        if 'vulnerable' in msg_lower or 'cve' in msg_lower:
            return 'known_vulnerability'
        if 'breach' in msg_lower or 'padding oracle' in msg_lower:
            return 'crypto_weakness'
        return 'misconfig'
    def severity_from_nikto(self,msg: str) -> str:
        msg_lower = msg.lower()
        if 'vulnerable' in msg_lower and 'not vulnerable' not in msg_lower:
            return 'high'
        if 'breach' in msg_lower or 'padding oracle' in msg_lower:
            return 'medium'
        if 'missing' in msg_lower or 'suggested' in msg_lower:
            return 'low'
        if 'uncommon header' in msg_lower:
            return 'info'
        return 'low'
    def wapiti_scan(self) -> list[GeneralFinding]:
        with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as f:
            tmp_path = f.name
        command = [
            'wapiti',
            '-u', self.url,
            '--scope', 'url',
            '-m', 'sql,xss,xxe,ssrf,redirect,csrf,brute_login_form',
            '--max-links-per-page', '50',
            '--max-files-per-dir', '50',
            '--depth', '2',
            '--timeout', '10',
            '--max-scan-time', '120',
            '-f', 'json',
            '-o', tmp_path,
            '--no-bugreport'
        ]

        subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        findings = []
        try:
            with open(tmp_path, encoding='utf-8') as f:
                data = json.load(f)
            vulns = data.get('vulnerabilities', {})
            for category, items in vulns.items():
                if not items:
                    continue
                for item in items:
                    level = item.get('level', 1)
                    findings.append(GeneralFinding(
                        source_tool='wapiti',
                        category=category.lower().replace(' ', '_'),
                        severity=self.severity_from_wapiti_level(level),
                        url=item.get('path', self.url),
                        description=item.get('info', ''),
                        reference=self.extract_reference(item.get('info', '')),
                        raw_id=category
                    ))
        except (json.JSONDecodeError, FileNotFoundError) as e:
            print(f'Lỗi khi đọc file Wapiti: {e}')
        finally:
            os.unlink(tmp_path)
        return findings
    def severity_from_wapiti_level(self,level: int) -> str:
        mapping = {1: 'low', 2: 'medium', 3: 'high'}
        return mapping.get(level, 'low')
    def extract_reference(self,output: str) -> str | None:
            match = re.search(r'https?://\S+', output)
            return match.group(0) if match else None
    def general_vuln_scan(self) -> list[dict]:
        nikto_findings = self.nikto_scan()
        wapiti_findings = self.wapiti_scan()

        all_findings = nikto_findings + wapiti_findings

        severity_order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3, 'info': 4, None: 5}
        all_findings.sort(key=lambda x: severity_order.get(x.severity, 99))

        return [asdict(f) for f in all_findings]
    def endpoint_scan(self, wordlist: str = "/usr/share/wordlists/dirb/common.txt") -> list[dict]:
        target = f"{self.url.rstrip('/')}/FUZZ"

        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
            out_path = tmp.name
        command = [
            'ffuf',
            '-u', target,
            '-w', wordlist,
            '-mc', '200,301,302,403',
            '-t', '50',
            '-timeout', '5',
            '-o', out_path,     
            '-of', 'json',      
            '-s',             
        ]

        try:
            subprocess.run(command, capture_output=True, text=True, timeout=120)

            if not os.path.exists(out_path) or os.path.getsize(out_path) == 0:
                return []

            with open(out_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            return [{
                'url': r.get('url'),
                'status': r.get('status'),
                'length': r.get('length'),
                'words': r.get('words'),
            } for r in data.get('results', [])]

        except (subprocess.TimeoutExpired, json.JSONDecodeError):
            return []
        finally:
            if os.path.exists(out_path):
                os.remove(out_path)
if __name__ == "__main__":
    scraper=ToolScraper('http://burpbountylab.com')
    report={}
    start=time.perf_counter()
    report=scraper.endpoint_scan()
    execute_time=time.perf_counter()-start
    print(f'Thời gian quét: {execute_time:.6f} giây')
    print(json.dumps(report,indent=4,ensure_ascii=False))