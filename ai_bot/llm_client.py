from openai import OpenAI

# Ollama client
client = OpenAI(
    base_url="http://localhost:11434/v1",
    api_key="ollama",
    timeout=120.0,
)

MODEL_NAME = "model-qlks"


# Diễn giải feature thành dấu hiệu bảo mật dễ hiểu.
FEATURE_DESCRIPTIONS = {
    "has_ip_address_in_url": {
        1: "Domain sử dụng địa chỉ IP thay vì tên miền.",
        0: "Domain sử dụng tên miền, không phải địa chỉ IP."
    },

    "has_sus_sign": {
        1: "Domain chứa ký tự đáng ngờ.",
        0: "Domain không chứa ký tự đáng ngờ."
    },

    "has_prefix": {
        1: "Domain chứa dấu gạch ngang (-).",
        0: "Domain không chứa dấu gạch ngang (-)."
    },

    "has_signature": {
        0: "Domain thuộc nhóm đuôi .gov.vn, .gov hoặc .vn.",
        1: "Domain thuộc nhóm đuôi khác, không nằm trong các nhóm được quy định.",
        2: "Domain thuộc nhóm đuôi .com, .org, .net hoặc .edu."
    },

    "has_icon": {
        0: "Website có khai báo biểu tượng shortcut icon.",
        1: "Không tìm thấy khai báo shortcut icon trên website."
    },

    "long_url": {
        0: "Domain có độ dài không quá 40 ký tự.",
        1: "Domain có độ dài lớn hơn 40 ký tự."
    },

    "domain_has_https": {
        1: "Chuỗi domain đầu vào có chứa HTTPS.",
        0: "Chuỗi domain đầu vào không chứa HTTPS."
    },

    "shortcut_url": {
        1: "Phát hiện domain thuộc danh sách dịch vụ rút gọn URL.",
        0: "Không phát hiện domain thuộc danh sách dịch vụ rút gọn URL."
    },

    "has_index": {
        1: "Không tìm thấy kết quả lập chỉ mục của domain trên Google.",
        0: "Tìm thấy kết quả lập chỉ mục của domain trên Google."
    },

    "has_sus_port": {
        1: "Website có ít nhất một cổng đang mở nằm ngoài danh sách cổng phổ biến được quy định.",
        0: "Không phát hiện cổng đang mở nằm ngoài danh sách cổng phổ biến được quy định."
    },

    "has_dns_records": {
        0: "Domain có ít nhất một bản ghi DNS được phát hiện.",
        1: "Không phát hiện bản ghi DNS của domain."
    },

    "short_domain_age": {
        1: "Domain có tuổi đời dưới 1 năm.",
        0: "Domain có tuổi đời từ 1 năm trở lên."
    },

    "short_domain_registation_length": {
        1: "Thời hạn đăng ký domain dưới 1 năm.",
        0: "Thời hạn đăng ký domain từ 1 năm trở lên."
    },

    "trusted_ssl_certificate": {
        -1: "Không lấy được chứng chỉ SSL/TLS.",
        0: "Nhà phát hành chứng chỉ SSL/TLS thuộc danh sách được crawler đánh dấu đáng tin cậy.",
        1: "Không xác định được nhà phát hành chứng chỉ SSL/TLS thuộc danh sách đáng tin cậy hoặc không lấy được chứng chỉ hợp lệ.",
        2: "Nhà phát hành chứng chỉ SSL/TLS thuộc danh sách được crawler đánh dấu khả nghi."
    },

    "disabled_right_click": {
        1: "Website có đoạn mã vô hiệu hóa chức năng chuột phải.",
        0: "Không phát hiện đoạn mã vô hiệu hóa chức năng chuột phải."
    },

    "on_mouse_over": {
        1: "Website có đoạn mã onmouseover=\"window.status\".",
        0: "Không phát hiện đoạn mã onmouseover=\"window.status\"."
    },

    "multi_web_forward": {
        1: "Website có hơn 2 lần chuyển hướng HTTP.",
        0: "Website có không quá 2 lần chuyển hướng HTTP."
    },

    "abnormal_url_anchor": {
        1: "Tỷ lệ liên kết có href=\"#\" vượt quá 60% tổng số liên kết.",
        0: "Tỷ lệ liên kết có href=\"#\" không vượt quá 60% tổng số liên kết."
    },

    "has_emc": {
        1: "Không có kết nối emc.",
        0: "Có kết nối emc."
    },

    "has_iframe_hidden": {
        1: "Phát hiện iframe ẩn trên website.",
        0: "Không phát hiện iframe ẩn."
    },

    "has_nca": {
        0: "Domain có phản hồi HTTP 200 từ trang tra cứu tín nhiệm mạng.",
        1: "Domain không nhận được phản hồi HTTP 200 từ trang tra cứu tín nhiệm mạng."
    },

    "high_web_rank": {
        0: "Website có thứ hạng quốc gia dưới 100.000 theo dữ liệu Similarweb.",
        1: "Website không có thứ hạng quốc gia dưới 100.000 theo dữ liệu Similarweb hoặc không tìm thấy thông tin thứ hạng."
    },

    "high_domain_rating": {
        0: "Domain có Domain Rating lớn hơn 50 theo dữ liệu Ahrefs.",
        1: "Domain có Domain Rating không lớn hơn 50 theo dữ liệu Ahrefs."
    },
}

def build_feature_findings(feature_impacts):
    """Chuyển các feature SHAP thành dấu hiệu dễ hiểu."""

    findings = []

    for item in feature_impacts:
        feature = item.feature
        value = item.value
        impact = item.impact

        descriptions = FEATURE_DESCRIPTIONS.get(feature)

        if descriptions is None:
            continue

        try:
            value = int(value)
        except (ValueError, TypeError):
            continue

        if value not in descriptions:
            continue

        findings.append({
            "feature": feature,
            "description": descriptions[value],
            "value": value,
            "shap": float(impact),
        })

    return findings


def explain_result(result):
    """Tạo nhận xét ngắn gọn từ kết quả phân tích website."""

    findings = build_feature_findings(result.feature_impacts)

    if result.label == "phishing":
        conclusion = "Website được mô hình phân loại là phishing."
    elif result.label == "suspicious":
        conclusion = "Website được mô hình phân loại là suspicious."
    elif result.label == "real":
        conclusion = "Website được mô hình phân loại là real."
    else:
        conclusion = f"Mô hình trả về nhãn {result.label}."

    if not findings:
        return conclusion + " Chưa có đủ dấu hiệu để giải thích chi tiết."

    finding_text = "\n".join(
        f"- {item['description']}"
        for item in findings
    )

    prompt = f"""
Hãy viết một đoạn nhận xét ngắn bằng tiếng Việt về kết quả phân tích website.

Kết quả:
- Nhãn: {result.label}
- Điểm rủi ro phishing: {result.score}/100
- Độ tin cậy: {result.confidence:.2%}

Các dấu hiệu được phát hiện:
{finding_text}

Quy tắc:
- Viết tự nhiên như một chuyên gia đang nhận xét kết quả kiểm tra.
- Nêu những dấu hiệu đáng chú ý nhất.
- Giải thích website có những điểm đáng lo ngại nào.
- Liên hệ với kết quả phân loại nhưng không khẳng định tuyệt đối.
- Không nhắc đến SHAP, feature, prompt hay nhiệm vụ.
- Không tự thêm thông tin ngoài dữ liệu.
- Không lặp lại nguyên văn danh sách dấu hiệu.
- Chỉ viết 2-4 câu.
- Không viết tiêu đề, không tạo danh sách.

Chỉ trả về đoạn nhận xét cuối cùng.
"""

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Bạn là chuyên gia nhận xét kết quả kiểm tra "
                        "an toàn website. Hãy viết ngắn gọn, tự nhiên "
                        "và chỉ dựa trên dữ liệu được cung cấp."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            temperature=0,
        )

        explanation = response.choices[0].message.content

        if not explanation or not explanation.strip():
            return conclusion + " Chưa tạo được nhận xét chi tiết."

        return conclusion + "\n" + explanation.strip()

    except Exception:
        return conclusion + "\nKhông thể tạo nhận xét chi tiết bằng LLM."
