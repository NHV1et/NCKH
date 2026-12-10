import subprocess
import json
from dataclasses import dataclass, asdict
@dataclass
class TechInfo:
    plugin: str            # tên plugin: 'Bootstrap', 'JQuery', 'HTTPServer'...
    category: str          # quy nhóm: 'framework' | 'server' | 'cms' | 'library' | 'other'
    value: str | None      # giá trị chính (version, string đầu tiên)
    details: list[str]     # toàn bộ string trả về (nếu nhiều hơn 1)
    module: list[str]      # thông tin module bổ sung nếu có

@dataclass
class WhatWebResult:
    technologies: list[dict]
CATEGORY_MAP = {
    'HTTPServer': 'server',
    'nginx': 'server',
    'Apache': 'server',
    'IIS': 'server',
    'ASP_NET': 'framework',
    'Bootstrap': 'framework',
    'JQuery': 'library',
    'React': 'framework',
    'Vue.js': 'framework',
    'WordPress': 'cms',
    'Joomla': 'cms',
    'Drupal': 'cms',
    'Telerik-UI': 'framework',
    'PHP': 'language',
    'X-Powered-By': 'server',
}
METADATA_PLUGINS = {
    'IP', 'Country', 'Email', 'Title', 'Meta-Author',
    'UncommonHeaders', 'X-Frame-Options', 'Open-Graph-Protocol',
    'HTML5', 'Frame', 'Script',
}
class TechScanner:
    def __init__(self, url):
        self.url = url
    def whatweb_scan(self):
            try:
                command = [
                    'whatweb',
                    self.url,
                    '--log-json', '-',
                    '-q'
                ]
                result = subprocess.run(command, capture_output=True, text=True)
                if result.stdout:
                    try:
                        data = json.loads(result.stdout)
                        entry = data[0]
                        plugins = entry.get('plugins', {})

                        technologies = []
                        for plugin_name, plugin_data in plugins.items():
                            if plugin_name in METADATA_PLUGINS:
                                continue 

                            strings = plugin_data.get('string', [])
                            versions = plugin_data.get('version', [])
                            module = plugin_data.get('module', [])

                            # Ưu tiên version nếu có, không thì lấy string đầu
                            value = versions[0] if versions else (strings[0] if strings else None)
                            details = versions if versions else strings

                            technologies.append(TechInfo(
                                plugin=plugin_name,
                                category=CATEGORY_MAP.get(plugin_name, 'other'),
                                value=value,
                                details=details,
                                module=module
                            ))

                        return [asdict(tech) for tech in technologies]
                    except json.JSONDecodeError:
                        return f"[!] Lỗi: Không thể phân tích kết quả JSON từ whatweb."
            except subprocess.CalledProcessError as e:
                return f"[!] Lỗi: {e.stderr}"
    def get_plugin_value(self,plugins: dict, name: str) -> str | None:
        plugin = plugins.get(name, {})
        strings = plugin.get('string', [])
        return strings[0] if strings else None
if __name__ == "__main__":
    scanner = TechScanner("burpbountylab.com")
    result = scanner.whatweb_scan()
    print(json.dumps(result, indent=2, ensure_ascii=False))