"""One-time script to generate 200 CRM accounts + contacts CSVs."""

import csv
import random
from pathlib import Path

random.seed(42)

INDUSTRIES = [
    "Software", "Financial Services", "Cybersecurity", "Logistics", "Data Infrastructure",
    "Consulting", "Manufacturing", "Telecom", "Energy", "Retail", "Healthcare",
    "Insurance", "Real Estate", "EdTech", "LegalTech", "MarTech", "HR Tech",
    "FinTech", "CleanTech", "AgriTech", "BioTech", "Aerospace", "Media",
    "Automotive", "Construction",
]

EMPLOYEE_BANDS = ["1-50", "51-200", "201-500", "501-1000", "1001-5000", "5001+"]

LIFECYCLE_STAGES = ["Lead", "MQL", "SQL", "Opportunity"]

TIERS = ["Tier 1", "Tier 2", "Tier 3"]
TIER_WEIGHTS = [0.15, 0.35, 0.50]

STATUSES = ["Active", "Active", "Active", "Prospecting"]

OWNERS = [
    "Leah Bennett", "Caleb Morris", "Iris Delgado", "Arjun Mehta", "Nina Rahman",
    "Marcus Cole", "Elena Voss", "Derek Chang", "Priya Sharma", "Lucas Webb",
]

FIRST_NAMES = [
    "Avery", "Jordan", "Taylor", "Riley", "Parker", "Quinn", "Morgan", "Casey",
    "Reese", "Skyler", "Logan", "Harper", "Dana", "Sam", "Alex", "Jamie",
    "Drew", "Blake", "Cameron", "Devon", "Emery", "Finley", "Hayden", "Jesse",
    "Kai", "Lane", "Micah", "Noel", "Oakley", "Peyton", "Regan", "Sage",
    "Tatum", "Val", "Wren", "Zion", "Arden", "Blair", "Charlie", "Darcy",
    "Eden", "Frankie", "Gray", "Harley", "Indigo", "Jules", "Kendall", "Linden",
    "Marlowe", "Nico", "Onyx", "Phoenix", "Remy", "Shea", "Toby", "Uma",
    "Winter", "Xen", "Yael", "Zephyr", "Aiden", "Brynn", "Cleo", "Dane",
    "Ellis", "Fern", "Greer", "Holland", "Ivory", "Jude", "Kit", "Lyric",
    "Milan", "Nash", "Ori", "Pax", "Raine", "Sloane", "True", "Vesper",
]

LAST_NAMES = [
    "Nguyen", "Patel", "Garcia", "Chen", "Rivera", "Morris", "Walker", "Reed",
    "Carter", "Diaz", "Foster", "Bennett", "Kim", "O'Connor", "Wright", "Santos",
    "Vasquez", "Lee", "Brooks", "Zhang", "Murphy", "Wells", "Fisher", "Hoffman",
    "Alvarez", "Sato", "Hart", "Romano", "Hayes", "Nakamura", "Callahan", "Park",
    "Singh", "Johansson", "Kowalski", "Fernandez", "Ivanov", "Tanaka", "Schmidt",
    "Andersen", "Okafor", "Liu", "Moreau", "Petrov", "Costa", "Becker", "Stein",
    "Novak", "Larsson", "Choi", "Dubois", "Yamamoto", "Russo", "Mendez", "Kang",
    "Eriksson", "Volkov", "Suzuki", "Tran", "Lam", "Wu", "Huang", "Lin",
    "Yang", "Zhou", "Xu", "Sun", "Ma", "Hu", "Guo", "He",
    "Wang", "Li", "Zhao", "Deng", "Feng", "Luo", "Xie", "Song",
]

TITLES = [
    "VP Marketing", "Head of RevOps", "Director Demand Gen", "CMO", "VP Sales Ops",
    "Growth Lead", "Marketing Manager", "RevOps Director", "Demand Gen Manager",
    "Digital Marketing Lead", "Revenue Operations", "Senior Growth Manager",
    "Marketing Analyst", "CFO", "COO", "Account Manager", "Head of Growth",
    "Product Manager", "Director of Sales", "Marketing Lead", "Growth Strategist",
    "Head of Partnerships", "Revenue Manager", "VP RevOps", "Business Development",
    "Chief Revenue Officer", "Content Marketing Manager", "SDR Manager",
    "Customer Success Lead", "Sales Operations Analyst", "VP Product Marketing",
    "Brand Manager", "Performance Marketing Lead", "ABM Manager",
    "Field Marketing Manager", "Channel Partner Manager", "GTM Strategist",
]

COMPANY_PREFIXES = [
    "Northstar", "Summit", "BluePeak", "Velocity", "Crescent", "Harbor", "Granite",
    "Orbit", "Signal", "Evergreen", "Apex", "Nimbus", "Terra", "CloudBridge",
    "Pinnacle", "StreamLine", "DataForge", "Nova", "InsightPeak", "OceanBase",
    "BrightEdge", "Quantum", "Helix", "Vertex", "ClearPath", "Ironclad", "Cascade",
    "Meridian", "Crimson", "Sapphire", "Ember", "Frost", "Cobalt", "Zenith",
    "Atlas", "Prism", "Anchor", "Ridge", "Beacon", "Forge", "Lunar", "Stratos",
    "Pacific", "Sterling", "Vanguard", "Eclipse", "Polaris", "Onyx", "Tidal",
    "Radiant", "Horizon", "Arrow", "Nexus", "Mosaic", "Sable", "Opal",
    "Flint", "Sequoia", "Coral", "Ember", "Axiom", "Keystone", "Basalt",
    "Aether", "Zephyr", "Quartz", "Lumen", "Cirrus", "Borealis", "Solstice",
]

COMPANY_SUFFIXES = [
    "Analytics", "Capital", "Security", "Logistics", "Data", "Advisors",
    "Industrial", "Networks", "Energy", "Retail", "Solutions", "AI",
    "Systems", "Cloud", "Group", "Corp", "Technologies", "Labs",
    "Platforms", "Digital", "Dynamics", "Ventures", "Works", "Health",
    "Partners", "Studios", "Innovations", "Research", "Software", "Services",
]


def generate_company_name(idx: int) -> str:
    prefix = COMPANY_PREFIXES[idx % len(COMPANY_PREFIXES)]
    suffix = COMPANY_SUFFIXES[idx % len(COMPANY_SUFFIXES)]
    # Avoid duplicates by mixing
    if idx >= len(COMPANY_PREFIXES):
        suffix = COMPANY_SUFFIXES[(idx * 7 + 3) % len(COMPANY_SUFFIXES)]
    return f"{prefix} {suffix}"


def generate_domain(company_name: str) -> str:
    return company_name.lower().replace(" ", "-").replace("'", "") + ".com"


def generate_person_name(idx: int) -> str:
    first = FIRST_NAMES[idx % len(FIRST_NAMES)]
    last = LAST_NAMES[idx % len(LAST_NAMES)]
    return f"{first} {last}"


def generate_linkedin_slug(name: str, idx: int) -> str:
    slug = name.lower().replace(" ", "-").replace("'", "")
    return f"{slug}-{idx}"


def main() -> None:
    out_dir = Path(__file__).resolve().parent.parent / "data"
    out_dir.mkdir(exist_ok=True)

    accounts_path = out_dir / "crm_accounts_sample.csv"
    contacts_path = out_dir / "crm_contacts_sample.csv"

    accounts = []
    contacts = []

    for i in range(200):
        acct_id = f"CRM-A-{i + 1:04d}"
        company = generate_company_name(i)
        domain = generate_domain(company)
        industry = random.choice(INDUSTRIES)
        emp = random.choice(EMPLOYEE_BANDS)
        owner = random.choice(OWNERS)
        lifecycle = random.choice(LIFECYCLE_STAGES)
        tier = random.choices(TIERS, weights=TIER_WEIGHTS, k=1)[0]
        status = random.choice(STATUSES)
        day = random.randint(1, 28)
        last_activity = f"2026-03-{day:02d}"

        accounts.append({
            "crm_account_id": acct_id,
            "company_name": company,
            "domain": domain,
            "industry": industry,
            "employee_band": emp,
            "owner_name": owner,
            "lifecycle_stage": lifecycle,
            "target_tier": tier,
            "status": status,
            "last_activity_date": last_activity,
        })

        # 1-2 contacts per account
        n_contacts = 1 if random.random() < 0.6 else 2
        for j in range(n_contacts):
            contact_idx = i * 2 + j
            contact_id = f"CRM-C-{contact_idx + 1001:04d}"
            name = generate_person_name(contact_idx)
            title = random.choice(TITLES)
            email = f"{name.lower().replace(' ', '.')}@{domain}"
            linkedin_slug = generate_linkedin_slug(name, contact_idx + 1001)
            linkedin_url = f"https://www.linkedin.com/in/{linkedin_slug}"
            phone = f"+1-415-555-{contact_idx + 100:04d}"

            contacts.append({
                "crm_contact_id": contact_id,
                "crm_account_id": acct_id,
                "full_name": name,
                "title": title,
                "email": email,
                "linkedin_url": linkedin_url,
                "phone": phone,
                "status": "Active",
            })

    with accounts_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(accounts[0].keys()))
        writer.writeheader()
        writer.writerows(accounts)

    with contacts_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(contacts[0].keys()))
        writer.writeheader()
        writer.writerows(contacts)

    print(f"Generated {len(accounts)} accounts -> {accounts_path}")
    print(f"Generated {len(contacts)} contacts -> {contacts_path}")


if __name__ == "__main__":
    main()
