
import re
import csv
from collections import defaultdict
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

RISK_INDICATORS = {
    "registration fee": 25,
    "training fee": 20,
    "pay before joining": 30,
    "guaranteed job": 15,
    "no interview": 20,
    "urgent hiring": 10,
    "personal bank account": 25,
    "whatsapp only": 15,
    "no experience required": 5
}

FREE_EMAIL_DOMAINS = {
    "gmail.com", "yahoo.com", "outlook.com",
    "hotmail.com", "rediffmail.com", "icloud.com"
}

TRACKING_PARAMETERS = {
    "utm_source", "utm_medium", "utm_campaign",
    "utm_term", "utm_content", "fbclid", "gclid"
}


def extract_details(text):

    emails = list(set(re.findall(
        r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+', text
    )))

    phones = list(set(re.findall(
        r'\+?\d[\d\s()-]{7,}\d', text
    )))

    urls = list(set(re.findall(
        r'https?://[^\s<>"\']+|www\.[^\s<>"\']+',
        text
    )))

    salary_match = re.search(
        r'(?:salary|stipend|pay|ctc)\s*[:\-]?\s*(?:INR|Rs\.?|₹)?\s*[\d,]+(?:\s*-\s*[\d,]+)?(?:\s*(?:per month|monthly|per annum|LPA))?',
        text,
        re.IGNORECASE
    )

    salary = salary_match.group(0) if salary_match else "Not mentioned"

    company_match = re.search(
        r'(?:company|organization)\s*[:\-]\s*([^\n]+)',
        text,
        re.IGNORECASE
    )

    company = company_match.group(1).strip() if company_match else "Not identified"

    role_match = re.search(
        r'(?:job role|position|role)\s*[:\-]\s*([^\n]+)',
        text,
        re.IGNORECASE
    )

    role = role_match.group(1).strip() if role_match else "Not identified"

    description_match = re.search(
        r'(?:description|job description)\s*[:\-]\s*(.*)',
        text,
        re.IGNORECASE | re.DOTALL
    )

    description = description_match.group(1).strip() if description_match else text

    return {
        "company": company,
        "role": role,
        "salary": salary,
        "emails": emails,
        "phones": phones,
        "urls": urls,
        "description": description
    }


def calculate_risk(text):

    score = 0
    detected = []

    text_lower = text.lower()

    for keyword, points in RISK_INDICATORS.items():

        pattern = r'\b' + re.escape(keyword) + r'\b'

        matches = list(re.finditer(pattern, text_lower))

        for match in matches:

            before = text_lower[max(0, match.start() - 30):match.start()]

            if re.search(
                r'\b(no|not|without|never|free of)\s+(?:\w+\s+){0,2}$',
                before
            ):
                continue

            score += points
            detected.append({
                "indicator": keyword,
                "points": points
            })
            break

    score = min(score, 100)

    if score >= 50:
        level = "HIGH RISK"
    elif score >= 25:
        level = "NEEDS HUMAN REVIEW"
    else:
        level = "LOW RISK"

    return score, level, detected


def normalize_url(url):

    if url.startswith("www."):
        url = "https://" + url

    parts = urlsplit(url)

    filtered_params = [
        (key, value)
        for key, value in parse_qsl(parts.query)
        if key.lower() not in TRACKING_PARAMETERS
        and not key.lower().startswith("utm_")
    ]

    path = parts.path.rstrip("/")

    normalized = urlunsplit((
        parts.scheme.lower(),
        parts.netloc.lower(),
        path,
        urlencode(filtered_params),
        ""
    ))

    return normalized


def detect_duplicates(all_urls):

    url_count = defaultdict(int)

    for url in all_urls:
        normalized_url = normalize_url(url)
        url_count[normalized_url] += 1

    duplicates = [
        url for url, count in url_count.items()
        if count > 1
    ]

    return duplicates


def analyze_email_domains(emails, company):

    findings = []

    company_domain = re.sub(
        r'[^a-z0-9]', '', company.lower().split()[0]
    ) if company != "Not identified" else ""

    for email in emails:

        domain = email.split("@")[-1].lower()

        if domain in FREE_EMAIL_DOMAINS:
            findings.append(
                email + " - Free email provider"
            )

        elif company_domain:

            domain_name = domain.split(".")[0]

            if company_domain not in domain_name and domain_name not in company_domain:
                findings.append(
                    email + " - Possible company/email domain mismatch"
                )

    return findings


def export_summary(results):

    with open(
        "risk_summary.csv",
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "Company", "Role", "Salary",
            "Emails", "Phones", "URLs",
            "Risk Score", "Risk Level",
            "Suspicious Indicators",
            "Email Domain Findings"
        ])

        for result in results:

            indicators = ", ".join(
                item["indicator"] + " (" +
                str(item["points"]) + " points)"
                for item in result["indicators"]
            )

            writer.writerow([
                result["company"],
                result["role"],
                result["salary"],
                ", ".join(result["emails"]),
                ", ".join(result["phones"]),
                ", ".join(result["urls"]),
                result["score"],
                result["level"],
                indicators,
                ", ".join(result["email_findings"])
            ])

    print("\nRisk summary exported successfully!")
    print("File name: risk_summary.csv")


def main():

    results = []
    all_urls = []

    print("=" * 55)
    print("       FAKE JOB ADVERTISEMENT RISK ANALYZER")
    print("=" * 55)

    while True:

        print("\nEnter job advertisement details.")
        print("Type END on a new line to finish:\n")

        lines = []

        while True:

            line = input()

            if line.strip().upper() == "END":
                break

            lines.append(line)

        advertisement = "\n".join(lines)

        if not advertisement.strip():
            print("No advertisement entered!")
            continue

        details = extract_details(advertisement)

        score, level, indicators = calculate_risk(advertisement)

        email_findings = analyze_email_domains(
            details["emails"],
            details["company"]
        )

        all_urls.extend(details["urls"])

        result = {
            **details,
            "score": score,
            "level": level,
            "indicators": indicators,
            "email_findings": email_findings
        }

        results.append(result)

        print("\n" + "=" * 55)
        print("          JOB ADVERTISEMENT ANALYSIS")
        print("=" * 55)

        print("Company:", details["company"])
        print("Role:", details["role"])
        print("Salary:", details["salary"])
        print("Emails:", details["emails"] or "Not found")
        print("Phone Numbers:", details["phones"] or "Not found")
        print("URLs:", details["urls"] or "Not found")

        print("\nEmail Domain Analysis:")

        if email_findings:
            for finding in email_findings:
                print("-", finding)
        else:
            print("No email domain concerns detected.")

        print("\nSuspicious Indicators:")

        if indicators:
            for item in indicators:
                print(
                    item["indicator"],
                    "-",
                    item["points"],
                    "points"
                )
        else:
            print("None detected.")

        print("\nRisk Score:", score, "/ 100")
        print("Risk Level:", level)

        print("=" * 55)

        choice = input(
            "\nAnalyze another advertisement? (yes/no): "
        ).strip().lower()

        if choice != "yes":
            break

    duplicates = detect_duplicates(all_urls)

    print("\n" + "=" * 55)
    print("             DUPLICATE URL REPORT")
    print("=" * 55)

    if duplicates:
        for url in duplicates:
            print("Duplicate URL:", url)
    else:
        print("No duplicate URLs found.")

    if results:
        export_summary(results)


if __name__ == "__main__":
    main()
