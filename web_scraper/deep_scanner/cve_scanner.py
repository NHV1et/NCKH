import subprocess
import json
import time
import re
import urllib.request
from dataclasses import dataclass, asdict
import xmltodict
from web_scraper.deep_scanner.risk_eval import PLINH_Model
def get_real_epss(cve_id):
    """Truy vấn API FIRST EPSS thực tế."""
    if not cve_id or not cve_id.startswith("CVE-"):
        return 0.01
    try:
        url = f"https://api.first.org/data/v1/epss?cve={cve_id}"
        req = urllib.request.urlopen(url, timeout=4)
        data = json.loads(req.read().decode())
        if data.get("data"):
            return float(data["data"][0]["epss"])
    except Exception:
        pass
    return 0.05
@dataclass
class CVEInfo:
    cve_id: str | None
    source_tool: str
    port: str | None
    service: str | None
    version: str | None
    exposure_level: float | None
    severity: str | None
    cvss_score: float | None
    epss_score: float | None 
    description: str | None
    source_script: str | None
    reference: str | None
    matched_at: str | None
class CVEScanner:
    def __init__(self, domain):
            self.domain = domain
    def run_nuclei_cve(self) -> list[CVEInfo]:
        command = [
            'nuclei', '-u', self.domain, '-j', '-silent',
            '-tags', 'cve',
            '-c', '30', '-timeout', '5', '-retries', '0',
            '-exclude-severity', 'info',
        ]

        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:
            return []

        if not result.stdout:
            return []

        cve_list = []
        for line in result.stdout.strip().split('\n'):
            if not line.strip():
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue

            info = data.get('info', {})
            classification = info.get('classification', {}) or {}
            cve_ids = classification.get('cve-id') or []
            refs = info.get('reference') or []

            cve_list.append(CVEInfo(
                cve_id=cve_ids[0] if cve_ids else None,
                source_tool='nuclei',
                port=None,
                service=None,
                version=None,
                severity=info.get('severity'),
                cvss_score=classification.get('cvss-score'),
                epss_score=get_real_epss(cve_ids[0]) if cve_ids else 0.01,
                description=info.get('description'),
                source_script=data.get('template-id'),
                reference=refs[0] if refs else None,
                matched_at=data.get('matched-at'),
            ))

        return cve_list
    def run_nmap_vuln(self) -> dict:
        command = [
            'nmap', '-sV', '--top-ports', '100', '--open', '-T4',
            '--script', 'vuln,vulners',
            '--script-timeout', '30',
            '-oX', '-', self.domain,
        ]
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=180)
            return json.loads(json.dumps(xmltodict.parse(result.stdout)))
        except (subprocess.TimeoutExpired, Exception):
            return {}
    def severity_from_score(self,score: float | None) -> str | None:
        if score is None:
            return None
        if score >= 9.0:
            return 'critical'
        if score >= 7.0:
            return 'high'
        if score >= 4.0:
            return 'medium'
        if score > 0:
            return 'low'
        return None
    def extract_reference(self,output: str) -> str | None:
        match = re.search(r'https?://\S+', output)
        return match.group(0) if match else None


    def normalize_nmap(self,raw_data: dict, target: str) -> list[CVEInfo]:
        cve_list = []
        cve_pattern = re.compile(r'CVE-\d{4}-\d{4,7}')

        try:
            host = raw_data['nmaprun']['host']
        except KeyError:
            return []

        ports_data = host.get('ports', {}).get('port', [])
        if isinstance(ports_data, dict):
            ports_data = [ports_data]
            if len(ports_data)>5:
                exposure_level=1
            else:
                exposure_level=0.8

        for port in ports_data:
            port_id = port.get('@portid', '')
            service = port.get('service', {})
            service_name = service.get('@name', '')
            service_version = f"{service.get('@product', '')} {service.get('@version', '')}".strip() or None

            scripts = port.get('script', [])
            if isinstance(scripts, dict):
                scripts = [scripts]

            for script in scripts:
                script_id = script.get('@id', '')
                output = script.get('@output', '')

                if script_id == 'vulners':
                    tables = script.get('table', [])
                    if isinstance(tables, dict):
                        tables = [tables]

                    for table in tables:
                        sub = table.get('table', [])
                        if isinstance(sub, dict):
                            sub = [sub]

                        for entry in sub:
                            fields = entry.get('elem', [])
                            if isinstance(fields, dict):
                                fields = [fields]

                            cve_id, score = None, None
                            for f in fields:
                                key, val = f.get('@key', ''), f.get('#text', '')
                                if key == 'id':
                                    cve_id = val
                                elif key == 'cvss':
                                    try:
                                        score = float(val)
                                    except (ValueError, TypeError):
                                        score = None

                            if cve_id and cve_pattern.match(cve_id):
                                cve_list.append(CVEInfo(
                                    cve_id=cve_id,
                                    source_tool='nmap',
                                    port=port_id,
                                    service=service_name,
                                    version=service_version,
                                    exposure_level=exposure_level,
                                    severity=self.severity_from_score(score),
                                    cvss_score=score,
                                    epss_score=get_real_epss(cve_id) if cve_id else 0.01,
                                    description=f"Version match: {service_version}",
                                    source_script='vulners',
                                    reference=f"https://vulners.com/cve/{cve_id}",
                                    matched_at=f"{target}:{port_id}",
                                ))
                else:
                    found_cves = set(cve_pattern.findall(output))
                    is_vulnerable = 'VULNERABLE' in output.upper() and \
                                    'NOT VULNERABLE' not in output.upper()

                    if found_cves:
                        for cve_id in found_cves:
                            cve_list.append(CVEInfo(
                                cve_id=cve_id,
                                source_tool='nmap',
                                port=port_id,
                                service=service_name,
                                version=service_version,
                                exposure_level=exposure_level,
                                severity='confirmed' if is_vulnerable else 'checked',
                                cvss_score=None,
                                epss_score=get_real_epss(cve_id) if cve_id else 0.01,
                                description=output[:300].strip(),
                                source_script=script_id,
                                reference=self.extract_reference(output),
                                matched_at=f"{target}:{port_id}",
                            ))
                    elif is_vulnerable:
                        cve_list.append(CVEInfo(
                            cve_id=None,
                            source_tool='nmap',
                            port=port_id,
                            service=service_name,
                            version=service_version,
                            severity='confirmed',
                            cvss_score=None,
                            epss_score=get_real_epss(None),
                            description=output[:300].strip(),
                            source_script=script_id,
                            reference=self.extract_reference(output),
                            matched_at=f"{target}:{port_id}",
                        ))

        return cve_list
    def summarize_cve_results(self) -> list[dict]:
        nmap_raw = self.run_nmap_vuln()
        nmap_cves = self.normalize_nmap(nmap_raw, self.domain)
        nuclei_cves = self.run_nuclei_cve()

        all_cves = nmap_cves + nuclei_cves

        seen: dict[str, CVEInfo] = {}
        no_cve_id = []

        for item in all_cves:
            if item.cve_id is None:
                no_cve_id.append(item)
                continue

            key = item.cve_id.upper().strip()   # chuẩn hóa case

            if key not in seen:
                seen[key] = item
                continue

            existing = seen[key]

            # Ưu tiên bản có cvss_score CAO HƠN
            existing_score = existing.cvss_score or 0
            item_score = item.cvss_score or 0

            if item_score > existing_score:
                # Giữ bản mới nhưng merge field thiếu từ bản cũ
                item.port = item.port or existing.port
                item.service = item.service or existing.service
                item.version = item.version or existing.version
                seen[key] = item
            else:
                # Giữ bản cũ nhưng bổ sung field thiếu từ bản mới
                existing.port = existing.port or item.port
                existing.service = existing.service or item.service
                existing.version = existing.version or item.version

        merged = list(seen.values()) + no_cve_id

        severity_order = {'critical': 0, 'high': 1, 'confirmed': 2,
                        'medium': 3, 'checked': 4, 'low': 5, None: 6}
        merged.sort(key=lambda x: severity_order.get(x.severity, 99))

        return [asdict(c) for c in merged]
if __name__ == "__main__":
    asset="vulnweb.com"
    scanner = CVEScanner(asset)
    results = scanner.summarize_cve_results()
    eval_model = PLINH_Model(actor_capability=3.5, asset_criticality=3.0)
    eval_results = eval_model.risk_assessment(results, eval_model.threat_intel_osint(asset))
    print(json.dumps(eval_results, indent=2, ensure_ascii=False))