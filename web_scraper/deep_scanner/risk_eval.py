import math
import json
import urllib.request
actor_capability = 3.5  # Mức độ khả năng của tác nhân đe dọa (1-5)
asset_criticality = 3.0  # Mức độ quan trọng của tài sản (1-5)
class PLINH_Model:
    def __init__(self,actor_capability: float=3.5, asset_criticality: float=3.0):
        self.actor_capability = actor_capability
        self.asset_criticality = asset_criticality
    def threat_intel_osint(self,target_domain: str) -> dict:
        i_osint = 0.3
        mentions = []

        try:
            otx_url = f"https://otx.alienvault.com/api/v1/indicators/domain/{target_domain}/general"
            req = urllib.request.Request(otx_url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as response:
                otx_data = json.loads(response.read().decode())
                pulse_count = otx_data.get("pulse_info", {}).get("count", 0)
                if pulse_count > 0:
                    i_osint += min(0.3, pulse_count * 0.1)
                    mentions.append(f"Xuất hiện trong {pulse_count} Threat Pulses trên AlienVault OTX")
        except Exception as e:
            mentions.append(f"AlienVault OTX API bypass/failed: {e}")


        i_osint = round(min(1.0, i_osint), 2)

        t_threat = {
            "target": target_domain,
            "actor_capability": self.actor_capability,
            "threat_intent": "High (Active Scanning / Targeted Campaign)",
            "active_campaign": True if i_osint > 0.3 else False,
            "i_osint": i_osint,
            "osint_mentions": mentions
        }

        print(f"Hệ số OSINT Mention (I_OSINT) = {i_osint}")
        return t_threat
    def risk_assessment(self, v_vulns: list, t_threat: dict) -> dict:
        """
        Tính toán Rủi ro theo chuẩn NIST SP 800-30 & plinh.
        Giữ nguyên toàn bộ cấu trúc toán học hiện tại.
        """

        i_osint = t_threat["i_osint"]
        epss_multiplier = 1.5 if i_osint > 0.3 else 1.0

        evaluated_vulns = []

        if len(v_vulns) > 0:
            fail_prob_product = 1.0
            for v in v_vulns:
                adjusted_epss = min(1.0, v["epss_score"] * epss_multiplier)
                likelihood = min(1.0, (v["cvss_score"] / 10.0) * adjusted_epss * (1 + i_osint) * (t_threat["actor_capability"] / 5.0))
                #impact = v["asset_criticality"] * v["exposure_level"]
                impact = self.asset_criticality * v["exposure_level"]
                nist_risk = likelihood * impact * 2.0

                fail_prob_product *= (1.0 - likelihood)

                v_eval = v.copy()
                v_eval["adjusted_epss"] = round(adjusted_epss, 4)
                v_eval["nist_likelihood"] = round(likelihood, 4)
                v_eval["nist_risk_score"] = round(nist_risk, 2)
                evaluated_vulns.append(v_eval)

            p_chain = 1.0 - fail_prob_product
        else:
            p_chain = 0.02

        h_context = 1.0 + ((len(v_vulns) * 1.0) / 5.0)
        r_plinh = -math.log(1.0 - p_chain + 1e-6) * h_context * t_threat["actor_capability"]

        avg_nist_risk = sum([v["nist_risk_score"] for v in evaluated_vulns]) / len(evaluated_vulns) if evaluated_vulns else 0.5

        risk_level = "CRITICAL" if r_plinh > 5.0 or avg_nist_risk > 7.0 else "HIGH" if r_plinh > 2.0 or avg_nist_risk > 4.0 else "MEDIUM" if r_plinh > 0.5 else "LOW"

        return {
            "p_chain_bayesian": round(p_chain, 4),
            "epss_multiplier_applied": epss_multiplier,
            "avg_nist_risk_score": round(avg_nist_risk, 2),
            "r_plinh_score": round(r_plinh, 2),
            "overall_risk_level": risk_level,
            "evaluated_vulnerabilities": evaluated_vulns
        }
