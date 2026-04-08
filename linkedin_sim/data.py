"""Generates realistic dummy LinkedIn data that overlaps with CRM sample accounts.

Each of the 5 posts has a UNIQUE set of engagement actors. 50% of actors per
post match CRM contacts (by LinkedIn URL slug or company name), enabling
identity resolution to find them. The other 50% are unresolved actors that
become candidates for Exa enrichment.
"""

from __future__ import annotations

import hashlib
import random
import time
from datetime import UTC, datetime, timedelta

# ── Simulated organization ───────────────────────────────────────────────

ORG_ID = "sim_org_123"
ORG_URN = f"urn:li:organization:{ORG_ID}"
ORG_NAME = "Catalyst Analytics"

# ── CRM-matched actors per post (pulled from generated CRM contacts) ────
# Each post gets its own unique pool. Slugs and companies match
# crm_contacts_sample.csv exactly so identity resolution finds them.

POST_1_CRM_ACTORS = [
    {"slug": "avery-nguyen-1001", "name": "Avery Nguyen", "title": "Field Marketing Manager", "company": "Northstar Analytics", "headline": "Field Marketing Manager | Northstar Analytics"},
    {"slug": "taylor-garcia-1003", "name": "Taylor Garcia", "title": "Head of RevOps", "company": "Summit Capital", "headline": "Head of RevOps at Summit Capital"},
    {"slug": "parker-rivera-1005", "name": "Parker Rivera", "title": "Revenue Operations", "company": "BluePeak Security", "headline": "Revenue Operations | BluePeak Security"},
    {"slug": "quinn-morris-1006", "name": "Quinn Morris", "title": "SDR Manager", "company": "BluePeak Security", "headline": "SDR Manager at BluePeak Security"},
    {"slug": "morgan-walker-1007", "name": "Morgan Walker", "title": "Marketing Manager", "company": "Velocity Logistics", "headline": "Marketing Manager | Velocity Logistics"},
    {"slug": "reese-carter-1009", "name": "Reese Carter", "title": "Business Development", "company": "Crescent Data", "headline": "Business Development at Crescent Data"},
    {"slug": "logan-foster-1011", "name": "Logan Foster", "title": "Director of Sales", "company": "Harbor Advisors", "headline": "Director of Sales | Harbor Advisors"},
    {"slug": "harper-bennett-1012", "name": "Harper Bennett", "title": "Growth Lead", "company": "Harbor Advisors", "headline": "Growth Lead | Harbor Advisors"},
    {"slug": "dana-kim-1013", "name": "Dana Kim", "title": "CFO", "company": "Granite Industrial", "headline": "CFO at Granite Industrial"},
    {"slug": "alex-wright-1015", "name": "Alex Wright", "title": "Product Manager", "company": "Orbit Networks", "headline": "Product Manager at Orbit Networks"},
    {"slug": "drew-vasquez-1017", "name": "Drew Vasquez", "title": "Growth Strategist", "company": "Signal Energy", "headline": "Growth Strategist | Signal Energy"},
    {"slug": "blake-lee-1018", "name": "Blake Lee", "title": "Chief Revenue Officer", "company": "Signal Energy", "headline": "CRO at Signal Energy"},
    {"slug": "cameron-brooks-1019", "name": "Cameron Brooks", "title": "Sales Operations Analyst", "company": "Evergreen Retail", "headline": "Sales Operations Analyst | Evergreen Retail"},
]

POST_2_CRM_ACTORS = [
    {"slug": "devon-zhang-1020", "name": "Devon Zhang", "title": "Digital Marketing Lead", "company": "Evergreen Retail", "headline": "Digital Marketing Lead | Evergreen Retail"},
    {"slug": "emery-murphy-1021", "name": "Emery Murphy", "title": "COO", "company": "Apex Solutions", "headline": "COO at Apex Solutions"},
    {"slug": "hayden-fisher-1023", "name": "Hayden Fisher", "title": "SDR Manager", "company": "Nimbus AI", "headline": "SDR Manager | Nimbus AI"},
    {"slug": "jesse-hoffman-1024", "name": "Jesse Hoffman", "title": "VP Sales Ops", "company": "Nimbus AI", "headline": "VP Sales Ops at Nimbus AI"},
    {"slug": "kai-alvarez-1025", "name": "Kai Alvarez", "title": "Field Marketing Manager", "company": "Terra Systems", "headline": "Field Marketing Manager | Terra Systems"},
    {"slug": "lane-sato-1026", "name": "Lane Sato", "title": "Product Manager", "company": "Terra Systems", "headline": "Product Manager at Terra Systems"},
    {"slug": "micah-hart-1027", "name": "Micah Hart", "title": "Head of Growth", "company": "CloudBridge Cloud", "headline": "Head of Growth | CloudBridge Cloud"},
    {"slug": "oakley-hayes-1029", "name": "Oakley Hayes", "title": "Marketing Analyst", "company": "Pinnacle Group", "headline": "Marketing Analyst at Pinnacle Group"},
    {"slug": "peyton-nakamura-1030", "name": "Peyton Nakamura", "title": "Digital Marketing Lead", "company": "Pinnacle Group", "headline": "Digital Marketing Lead | Pinnacle Group"},
    {"slug": "regan-callahan-1031", "name": "Regan Callahan", "title": "VP RevOps", "company": "StreamLine Corp", "headline": "VP RevOps | StreamLine Corp"},
    {"slug": "tatum-singh-1033", "name": "Tatum Singh", "title": "VP Sales Ops", "company": "DataForge Technologies", "headline": "VP Sales Ops at DataForge Technologies"},
    {"slug": "val-johansson-1034", "name": "Val Johansson", "title": "Field Marketing Manager", "company": "DataForge Technologies", "headline": "Field Marketing Manager | DataForge Technologies"},
    {"slug": "wren-kowalski-1035", "name": "Wren Kowalski", "title": "SDR Manager", "company": "Nova Labs", "headline": "SDR Manager | Nova Labs"},
]

POST_3_CRM_ACTORS = [
    {"slug": "arden-ivanov-1037", "name": "Arden Ivanov", "title": "Customer Success Lead", "company": "InsightPeak Platforms", "headline": "Customer Success Lead | InsightPeak Platforms"},
    {"slug": "blair-tanaka-1038", "name": "Blair Tanaka", "title": "RevOps Director", "company": "InsightPeak Platforms", "headline": "RevOps Director at InsightPeak Platforms"},
    {"slug": "charlie-schmidt-1039", "name": "Charlie Schmidt", "title": "VP Sales Ops", "company": "OceanBase Digital", "headline": "VP Sales Ops | OceanBase Digital"},
    {"slug": "eden-okafor-1041", "name": "Eden Okafor", "title": "Performance Marketing Lead", "company": "BrightEdge Dynamics", "headline": "Performance Marketing Lead | BrightEdge Dynamics"},
    {"slug": "gray-moreau-1043", "name": "Gray Moreau", "title": "Content Marketing Manager", "company": "Quantum Ventures", "headline": "Content Marketing Manager at Quantum Ventures"},
    {"slug": "harley-petrov-1044", "name": "Harley Petrov", "title": "Marketing Analyst", "company": "Quantum Ventures", "headline": "Marketing Analyst | Quantum Ventures"},
    {"slug": "indigo-costa-1045", "name": "Indigo Costa", "title": "Marketing Manager", "company": "Helix Works", "headline": "Marketing Manager at Helix Works"},
    {"slug": "jules-becker-1046", "name": "Jules Becker", "title": "CMO", "company": "Helix Works", "headline": "CMO | Helix Works"},
    {"slug": "kendall-stein-1047", "name": "Kendall Stein", "title": "SDR Manager", "company": "Vertex Health", "headline": "SDR Manager at Vertex Health"},
    {"slug": "marlowe-larsson-1049", "name": "Marlowe Larsson", "title": "Channel Partner Manager", "company": "ClearPath Partners", "headline": "Channel Partner Manager | ClearPath Partners"},
    {"slug": "nico-choi-1050", "name": "Nico Choi", "title": "Marketing Manager", "company": "ClearPath Partners", "headline": "Marketing Manager at ClearPath Partners"},
    {"slug": "onyx-dubois-1051", "name": "Onyx Dubois", "title": "VP Product Marketing", "company": "Ironclad Studios", "headline": "VP Product Marketing | Ironclad Studios"},
]

POST_4_CRM_ACTORS = [
    {"slug": "remy-russo-1053", "name": "Remy Russo", "title": "Sales Operations Analyst", "company": "Cascade Innovations", "headline": "Sales Operations Analyst | Cascade Innovations"},
    {"slug": "shea-mendez-1054", "name": "Shea Mendez", "title": "Director of Sales", "company": "Cascade Innovations", "headline": "Director of Sales at Cascade Innovations"},
    {"slug": "toby-kang-1055", "name": "Toby Kang", "title": "Field Marketing Manager", "company": "Meridian Research", "headline": "Field Marketing Manager | Meridian Research"},
    {"slug": "uma-eriksson-1056", "name": "Uma Eriksson", "title": "CMO", "company": "Meridian Research", "headline": "CMO at Meridian Research"},
    {"slug": "winter-volkov-1057", "name": "Winter Volkov", "title": "Growth Lead", "company": "Crimson Software", "headline": "Growth Lead | Crimson Software"},
    {"slug": "xen-suzuki-1058", "name": "Xen Suzuki", "title": "Senior Growth Manager", "company": "Crimson Software", "headline": "Senior Growth Manager at Crimson Software"},
    {"slug": "yael-tran-1059", "name": "Yael Tran", "title": "Growth Lead", "company": "Sapphire Services", "headline": "Growth Lead | Sapphire Services"},
    {"slug": "aiden-wu-1061", "name": "Aiden Wu", "title": "Account Manager", "company": "Ember Analytics", "headline": "Account Manager | Ember Analytics"},
    {"slug": "brynn-huang-1062", "name": "Brynn Huang", "title": "Head of Growth", "company": "Ember Analytics", "headline": "Head of Growth at Ember Analytics"},
    {"slug": "cleo-lin-1063", "name": "Cleo Lin", "title": "GTM Strategist", "company": "Frost Capital", "headline": "GTM Strategist | Frost Capital"},
    {"slug": "ellis-zhou-1065", "name": "Ellis Zhou", "title": "Account Manager", "company": "Cobalt Security", "headline": "Account Manager at Cobalt Security"},
    {"slug": "fern-xu-1066", "name": "Fern Xu", "title": "VP RevOps", "company": "Cobalt Security", "headline": "VP RevOps | Cobalt Security"},
]

POST_5_CRM_ACTORS = [
    {"slug": "greer-sun-1067", "name": "Greer Sun", "title": "Marketing Lead", "company": "Zenith Logistics", "headline": "Marketing Lead | Zenith Logistics"},
    {"slug": "holland-ma-1068", "name": "Holland Ma", "title": "Marketing Manager", "company": "Zenith Logistics", "headline": "Marketing Manager at Zenith Logistics"},
    {"slug": "ivory-hu-1069", "name": "Ivory Hu", "title": "CFO", "company": "Atlas Data", "headline": "CFO | Atlas Data"},
    {"slug": "kit-he-1071", "name": "Kit He", "title": "SDR Manager", "company": "Prism Advisors", "headline": "SDR Manager at Prism Advisors"},
    {"slug": "milan-li-1073", "name": "Milan Li", "title": "Channel Partner Manager", "company": "Anchor Industrial", "headline": "Channel Partner Manager | Anchor Industrial"},
    {"slug": "nash-zhao-1074", "name": "Nash Zhao", "title": "SDR Manager", "company": "Anchor Industrial", "headline": "SDR Manager at Anchor Industrial"},
    {"slug": "ori-deng-1075", "name": "Ori Deng", "title": "VP RevOps", "company": "Ridge Networks", "headline": "VP RevOps | Ridge Networks"},
    {"slug": "raine-luo-1077", "name": "Raine Luo", "title": "Director Demand Gen", "company": "Beacon Energy", "headline": "Director Demand Gen | Beacon Energy"},
    {"slug": "sloane-xie-1078", "name": "Sloane Xie", "title": "Revenue Manager", "company": "Beacon Energy", "headline": "Revenue Manager at Beacon Energy"},
    {"slug": "true-song-1079", "name": "True Song", "title": "Account Manager", "company": "Forge Retail", "headline": "Account Manager | Forge Retail"},
    {"slug": "vesper-nguyen-1080", "name": "Vesper Nguyen", "title": "Revenue Operations", "company": "Forge Retail", "headline": "Revenue Operations at Forge Retail"},
    {"slug": "avery-patel-1081", "name": "Avery Patel", "title": "Account Manager", "company": "Lunar Solutions", "headline": "Account Manager | Lunar Solutions"},
    {"slug": "jordan-garcia-1082", "name": "Jordan Garcia", "title": "Product Manager", "company": "Lunar Solutions", "headline": "Product Manager at Lunar Solutions"},
]

# ── Unresolved actors per post (no CRM match -- Exa enrichment candidates) ─
# Unique per post, no overlap with CRM data.

POST_1_UNRESOLVED = [
    {"slug": "river-zhang-4001", "name": "River Zhang", "title": "CTO", "company": "TerraVerde Solutions", "headline": "CTO | TerraVerde Solutions"},
    {"slug": "casey-murphy-4002", "name": "Casey Murphy", "title": "Product Manager", "company": "Altus Consulting", "headline": "Product Manager at Altus Consulting"},
    {"slug": "jordan-wells-4003", "name": "Jordan Wells", "title": "Director of Sales", "company": "Trellis Health", "headline": "Director of Sales | Trellis Health"},
    {"slug": "devon-fisher-4004", "name": "Devon Fisher", "title": "Marketing Lead", "company": "Canopy Digital", "headline": "Marketing Lead at Canopy Digital"},
    {"slug": "riley-hoffman-4005", "name": "Riley Hoffman", "title": "Growth Strategist", "company": "Ridgeline Corp", "headline": "Growth Strategist | Ridgeline Corp"},
    {"slug": "quinn-alvarez-4006", "name": "Quinn Alvarez", "title": "Head of Partnerships", "company": "NovaTech Ventures", "headline": "Head of Partnerships at NovaTech Ventures"},
    {"slug": "blake-patel-4007", "name": "Blake Patel", "title": "Revenue Manager", "company": "Uplift AI", "headline": "Revenue Manager | Uplift AI"},
    {"slug": "cameron-sato-4008", "name": "Cameron Sato", "title": "VP RevOps", "company": "Wavelength Media", "headline": "VP RevOps at Wavelength Media"},
    {"slug": "taylor-hart-4009", "name": "Taylor Hart", "title": "CMO", "company": "Pinecone Software", "headline": "CMO | Pinecone Software"},
    {"slug": "alex-romano-4010", "name": "Alex Romano", "title": "Business Development", "company": "Firebolt Labs", "headline": "Business Development | Firebolt Labs"},
    {"slug": "logan-hayes-4011", "name": "Logan Hayes", "title": "CEO", "company": "Heliosphere Inc", "headline": "CEO | Heliosphere Inc"},
    {"slug": "sam-nakamura-4012", "name": "Sam Nakamura", "title": "Engineering Manager", "company": "Stratum Data", "headline": "Engineering Manager at Stratum Data"},
    {"slug": "drew-callahan-4013", "name": "Drew Callahan", "title": "Chief Revenue Officer", "company": "Citrine Partners", "headline": "CRO at Citrine Partners"},
]

POST_2_UNRESOLVED = [
    {"slug": "parker-stone-4014", "name": "Parker Stone", "title": "VP Marketing", "company": "Tidewater Group", "headline": "VP Marketing at Tidewater Group"},
    {"slug": "morgan-kaye-4015", "name": "Morgan Kaye", "title": "Head of Growth", "company": "Silverline Analytics", "headline": "Head of Growth | Silverline Analytics"},
    {"slug": "skyler-dunn-4016", "name": "Skyler Dunn", "title": "Product Lead", "company": "Bastion Tech", "headline": "Product Lead at Bastion Tech"},
    {"slug": "reese-long-4017", "name": "Reese Long", "title": "Growth Manager", "company": "Ironbridge AI", "headline": "Growth Manager | Ironbridge AI"},
    {"slug": "dana-cho-4018", "name": "Dana Cho", "title": "Marketing Director", "company": "Nebula Systems", "headline": "Marketing Director at Nebula Systems"},
    {"slug": "jamie-fox-4019", "name": "Jamie Fox", "title": "COO", "company": "Daybreak Software", "headline": "COO | Daybreak Software"},
    {"slug": "avery-bell-4020", "name": "Avery Bell", "title": "RevOps Analyst", "company": "Crestview Capital", "headline": "RevOps Analyst at Crestview Capital"},
    {"slug": "casey-reed-4021", "name": "Casey Reed", "title": "Demand Gen Lead", "company": "Sagebrush Inc", "headline": "Demand Gen Lead | Sagebrush Inc"},
    {"slug": "harper-lane-4022", "name": "Harper Lane", "title": "VP Partnerships", "company": "Ridgeback Ventures", "headline": "VP Partnerships at Ridgeback Ventures"},
    {"slug": "sage-meyer-4023", "name": "Sage Meyer", "title": "GTM Lead", "company": "ArcLight Data", "headline": "GTM Lead | ArcLight Data"},
    {"slug": "finley-west-4024", "name": "Finley West", "title": "Content Strategist", "company": "Catalyst Consulting", "headline": "Content Strategist at Catalyst Consulting"},
    {"slug": "wren-shaw-4025", "name": "Wren Shaw", "title": "VP Sales", "company": "Stratton Labs", "headline": "VP Sales | Stratton Labs"},
    {"slug": "jude-torres-4026", "name": "Jude Torres", "title": "Product Marketing", "company": "Ember Digital", "headline": "Product Marketing at Ember Digital"},
]

POST_3_UNRESOLVED = [
    {"slug": "kit-mercer-4027", "name": "Kit Mercer", "title": "Growth Lead", "company": "Triton Analytics", "headline": "Growth Lead | Triton Analytics"},
    {"slug": "lyric-duval-4028", "name": "Lyric Duval", "title": "VP Marketing", "company": "Cobblestone Group", "headline": "VP Marketing at Cobblestone Group"},
    {"slug": "milan-cross-4029", "name": "Milan Cross", "title": "CMO", "company": "Falcon Dynamics", "headline": "CMO | Falcon Dynamics"},
    {"slug": "nash-price-4030", "name": "Nash Price", "title": "ABM Manager", "company": "Lakeshore Digital", "headline": "ABM Manager at Lakeshore Digital"},
    {"slug": "ori-blake-4031", "name": "Ori Blake", "title": "Revenue Manager", "company": "Greenfield Partners", "headline": "Revenue Manager | Greenfield Partners"},
    {"slug": "pax-grant-4032", "name": "Pax Grant", "title": "Director RevOps", "company": "Summit Edge AI", "headline": "Director RevOps at Summit Edge AI"},
    {"slug": "raine-kelly-4033", "name": "Raine Kelly", "title": "Sales Director", "company": "Ironwood Tech", "headline": "Sales Director | Ironwood Tech"},
    {"slug": "sloane-vance-4034", "name": "Sloane Vance", "title": "VP Sales Ops", "company": "Riviera Capital", "headline": "VP Sales Ops at Riviera Capital"},
    {"slug": "true-park-4035", "name": "True Park", "title": "Head of Growth", "company": "Keystone AI", "headline": "Head of Growth | Keystone AI"},
    {"slug": "vesper-king-4036", "name": "Vesper King", "title": "Marketing Manager", "company": "Starboard Inc", "headline": "Marketing Manager at Starboard Inc"},
    {"slug": "zion-reed-4037", "name": "Zion Reed", "title": "CFO", "company": "Broadreach Systems", "headline": "CFO | Broadreach Systems"},
    {"slug": "emery-dale-4038", "name": "Emery Dale", "title": "Brand Lead", "company": "Copperline Labs", "headline": "Brand Lead at Copperline Labs"},
]

POST_4_UNRESOLVED = [
    {"slug": "hayden-cole-4039", "name": "Hayden Cole", "title": "Engineering Lead", "company": "Vanguard Software", "headline": "Engineering Lead | Vanguard Software"},
    {"slug": "jesse-ramirez-4040", "name": "Jesse Ramirez", "title": "Product Architect", "company": "Polaris Data", "headline": "Product Architect at Polaris Data"},
    {"slug": "kai-reeves-4041", "name": "Kai Reeves", "title": "VP Engineering", "company": "Basalt Innovations", "headline": "VP Engineering at Basalt Innovations"},
    {"slug": "lane-voss-4042", "name": "Lane Voss", "title": "CTO", "company": "Crestline Tech", "headline": "CTO at Crestline Tech"},
    {"slug": "micah-ford-4043", "name": "Micah Ford", "title": "Head of Platform", "company": "Zenworks AI", "headline": "Head of Platform | Zenworks AI"},
    {"slug": "noel-rowe-4044", "name": "Noel Rowe", "title": "Staff Engineer", "company": "Ridgeview Labs", "headline": "Staff Engineer at Ridgeview Labs"},
    {"slug": "oakley-diaz-4045", "name": "Oakley Diaz", "title": "Data Lead", "company": "Windmill Analytics", "headline": "Data Lead | Windmill Analytics"},
    {"slug": "peyton-marsh-4046", "name": "Peyton Marsh", "title": "Growth Engineer", "company": "Aether Consulting", "headline": "Growth Engineer at Aether Consulting"},
    {"slug": "regan-hale-4047", "name": "Regan Hale", "title": "DevOps Manager", "company": "Beacon Digital", "headline": "DevOps Manager at Beacon Digital"},
    {"slug": "sage-chan-4048", "name": "Sage Chan", "title": "VP Data Science", "company": "Vertex Ventures", "headline": "VP Data Science at Vertex Ventures"},
    {"slug": "tatum-ross-4049", "name": "Tatum Ross", "title": "SRE Lead", "company": "Solstice Software", "headline": "SRE Lead | Solstice Software"},
    {"slug": "val-cruz-4050", "name": "Val Cruz", "title": "Platform Engineer", "company": "Cedarpoint Data", "headline": "Platform Engineer at Cedarpoint Data"},
]

POST_5_UNRESOLVED = [
    {"slug": "wren-bishop-4051", "name": "Wren Bishop", "title": "VP Marketing", "company": "Halcyon Group", "headline": "VP Marketing at Halcyon Group"},
    {"slug": "arden-wolf-4052", "name": "Arden Wolf", "title": "Growth Lead", "company": "Stonebridge AI", "headline": "Growth Lead | Stonebridge AI"},
    {"slug": "blair-paige-4053", "name": "Blair Paige", "title": "ABM Manager", "company": "Riverton Labs", "headline": "ABM Manager at Riverton Labs"},
    {"slug": "charlie-vega-4054", "name": "Charlie Vega", "title": "Revenue Manager", "company": "Peakview Capital", "headline": "Revenue Manager at Peakview Capital"},
    {"slug": "eden-marsh-4055", "name": "Eden Marsh", "title": "VP Demand Gen", "company": "Cornerstone Digital", "headline": "VP Demand Gen | Cornerstone Digital"},
    {"slug": "gray-chen-4056", "name": "Gray Chen", "title": "Head of RevOps", "company": "Luminary Systems", "headline": "Head of RevOps at Luminary Systems"},
    {"slug": "harley-tate-4057", "name": "Harley Tate", "title": "Sales Director", "company": "Bluewater Partners", "headline": "Sales Director | Bluewater Partners"},
    {"slug": "indigo-frost-4058", "name": "Indigo Frost", "title": "CMO", "company": "Coppervale Inc", "headline": "CMO at Coppervale Inc"},
    {"slug": "jules-kent-4059", "name": "Jules Kent", "title": "VP Sales Ops", "company": "Maplewave Tech", "headline": "VP Sales Ops | Maplewave Tech"},
    {"slug": "kendall-sharp-4060", "name": "Kendall Sharp", "title": "Growth Manager", "company": "Silveroak Analytics", "headline": "Growth Manager at Silveroak Analytics"},
    {"slug": "linden-beck-4061", "name": "Linden Beck", "title": "Marketing Director", "company": "Windhaven Labs", "headline": "Marketing Director at Windhaven Labs"},
    {"slug": "marlowe-dean-4062", "name": "Marlowe Dean", "title": "VP Partnerships", "company": "Oakridge Consulting", "headline": "VP Partnerships | Oakridge Consulting"},
    {"slug": "nico-vaughn-4063", "name": "Nico Vaughn", "title": "Director RevOps", "company": "Ironleaf Group", "headline": "Director RevOps at Ironleaf Group"},
]

# ── Per-post actor pools ────────────────────────────────────────────────

POST_ACTOR_POOLS: dict[str, dict] = {
    "sim_post_001": {"crm": POST_1_CRM_ACTORS, "unresolved": POST_1_UNRESOLVED},
    "sim_post_002": {"crm": POST_2_CRM_ACTORS, "unresolved": POST_2_UNRESOLVED},
    "sim_post_003": {"crm": POST_3_CRM_ACTORS, "unresolved": POST_3_UNRESOLVED},
    "sim_post_004": {"crm": POST_4_CRM_ACTORS, "unresolved": POST_4_UNRESOLVED},
    "sim_post_005": {"crm": POST_5_CRM_ACTORS, "unresolved": POST_5_UNRESOLVED},
}

# ── Posts ────────────────────────────────────────────────────────────────

_NOW = datetime.now(UTC)

POSTS = [
    {
        "id": "urn:li:share:sim_post_001",
        "urn": "urn:li:share:sim_post_001",
        "author": ORG_URN,
        "createdAt": int((_NOW - timedelta(days=2, hours=3)).timestamp() * 1000),
        "commentary": (
            "Excited to announce our latest product update! Catalyst Analytics now integrates "
            "directly with your CRM to surface social engagement signals alongside your pipeline. "
            "See which prospects are engaging with your content before your next outreach. "
            "Link in comments."
        ),
        "content": {
            "article": {
                "source": "https://catalyst-analytics.com/blog/crm-integration-launch"
            }
        },
    },
    {
        "id": "urn:li:share:sim_post_002",
        "urn": "urn:li:share:sim_post_002",
        "author": ORG_URN,
        "createdAt": int((_NOW - timedelta(days=5, hours=7)).timestamp() * 1000),
        "commentary": (
            "How Northstar Analytics used social attribution to increase their pipeline velocity by 34%. "
            "Their RevOps team identified warm accounts 2 weeks earlier by tracking LinkedIn engagement "
            "patterns. Full case study below."
        ),
        "content": {
            "article": {
                "source": "https://catalyst-analytics.com/case-study/northstar"
            }
        },
    },
    {
        "id": "urn:li:share:sim_post_003",
        "urn": "urn:li:share:sim_post_003",
        "author": ORG_URN,
        "createdAt": int((_NOW - timedelta(days=8, hours=1)).timestamp() * 1000),
        "commentary": (
            "The B2B buying committee has changed. 73% of buyers engage with vendor content on social "
            "before ever filling out a form. If your attribution model only tracks form fills, you are "
            "missing the majority of the buying journey. Here is what we are seeing in the data."
        ),
        "content": {},
    },
    {
        "id": "urn:li:share:sim_post_004",
        "urn": "urn:li:share:sim_post_004",
        "author": ORG_URN,
        "createdAt": int((_NOW - timedelta(days=11, hours=5)).timestamp() * 1000),
        "commentary": (
            "We are hiring! Looking for a Senior Data Engineer to join our platform team. "
            "You will work on real-time social signal processing, identity resolution at scale, "
            "and building the next generation of B2B attribution infrastructure. Remote-friendly."
        ),
        "content": {
            "article": {
                "source": "https://catalyst-analytics.com/careers/senior-data-engineer"
            }
        },
    },
    {
        "id": "urn:li:share:sim_post_005",
        "urn": "urn:li:share:sim_post_005",
        "author": ORG_URN,
        "createdAt": int((_NOW - timedelta(days=13, hours=4)).timestamp() * 1000),
        "commentary": (
            "Join us next Thursday for a live workshop: 'From Social Signals to Pipeline: "
            "Building an Attribution Engine That Actually Works'. We will walk through real examples "
            "of how intent scoring and opportunity attribution connect social engagement to revenue. "
            "Register below."
        ),
        "content": {
            "article": {
                "source": "https://catalyst-analytics.com/events/attribution-workshop"
            }
        },
    },
]

# ── Metrics per post (all above minimums: 1000+ impressions, 50+ clicks, 5+ reposts)

POST_METRICS = {
    "urn:li:share:sim_post_001": {"impressionCount": 3847, "likeCount": 52, "commentCount": 14, "shareCount": 9, "clickCount": 187},
    "urn:li:share:sim_post_002": {"impressionCount": 4532, "likeCount": 68, "commentCount": 12, "shareCount": 7, "clickCount": 224},
    "urn:li:share:sim_post_003": {"impressionCount": 2915, "likeCount": 44, "commentCount": 16, "shareCount": 12, "clickCount": 108},
    "urn:li:share:sim_post_004": {"impressionCount": 1823, "likeCount": 35, "commentCount": 8, "shareCount": 6, "clickCount": 73},
    "urn:li:share:sim_post_005": {"impressionCount": 2641, "likeCount": 41, "commentCount": 10, "shareCount": 8, "clickCount": 156},
}

# ── Comment text templates ───────────────────────────────────────────────

COMMENT_TEXTS = [
    "This is exactly what we have been looking for. Our team has been manually tracking this and it is painful.",
    "Great case study! Would love to see how this works for mid-market companies.",
    "We started using social signals for our outreach sequencing last quarter and conversion rates went up significantly.",
    "Interesting approach. How does this handle engagement from personal vs company pages?",
    "Congrats on the launch! The CRM integration is a game changer.",
    "We have been evaluating attribution tools and this stands out. Can we get a demo?",
    "The 73% stat is spot on. We see the same pattern in our pipeline data.",
    "Love the transparency here. Most vendors would not share this kind of data.",
    "Just shared this with our RevOps team. This is relevant to the scoring model we are building.",
    "How does the identity resolution handle cases where LinkedIn profiles do not match CRM records?",
    "We had a similar challenge at our company. Ended up building something in-house but this looks much more robust.",
    "The hiring post caught my eye. What is the tech stack?",
    "Registered for the workshop. Looking forward to learning more about the scoring methodology.",
    "This aligns well with the dark funnel thesis. Most B2B engagement happens before intent data tools pick it up.",
    "Would this work for companies that primarily use HubSpot instead of Salesforce?",
    "Fantastic results from Northstar. We are in a similar space and would love to chat about implementation.",
    "The opportunity attribution piece is what interests me most. How do you handle multi-touch?",
    "Finally, someone building for the actual buying process instead of the CRM process.",
    "Our sales team has been asking for exactly this kind of signal. Forwarding to our VP of Sales.",
    "Impressive click-through numbers. What is driving the engagement on these posts?",
    "We track similar metrics but lack the identity resolution layer. That is the missing piece.",
    "Do you support custom intent scoring models or is it a fixed algorithm?",
    "This would pair well with our ABM strategy. Would love to discuss integration options.",
    "The attribution framework is solid. How do you weight different engagement types?",
]

REPLY_TEXTS = [
    "Thanks for the kind words! Happy to set up a walkthrough.",
    "Great question - we handle both personal and company page engagement.",
    "Absolutely, we have several mid-market customers. The scoring adapts to account size.",
    "Yes, we support HubSpot natively alongside Salesforce.",
    "The identity resolution uses a multi-strategy cascade - LinkedIn URL, name matching, domain inference, and more.",
    "Would love to hear more about your use case. Feel free to DM!",
    "The tech stack is Python, PostgreSQL, and React. We process signals in near real-time.",
    "Custom scoring models are on the roadmap. Currently we offer configurable weights.",
]


def _make_actor_urn(slug: str) -> str:
    return f"urn:li:person:{slug}"


def _epoch_ms(dt: datetime) -> int:
    return int(dt.timestamp() * 1000)


def _get_post_actors(post_id: str) -> dict:
    """Get the unique actor pools for a given post."""
    post_key = post_id.split(":")[-1]  # e.g. "sim_post_001"
    return POST_ACTOR_POOLS.get(post_key, {"crm": [], "unresolved": []})


def generate_reactions(post_id: str, post_created_ms: int) -> list[dict]:
    """Generate reactions for a post with 50% CRM-matched actors."""
    post_key = post_id.split(":")[-1]
    seed = int(hashlib.md5(post_key.encode()).hexdigest()[:8], 16)
    rng = random.Random(seed)
    post_created = datetime.fromtimestamp(post_created_ms / 1000, tz=UTC)

    pools = _get_post_actors(post_id)
    crm_actors = list(pools["crm"])
    unresolved_actors = list(pools["unresolved"])

    # Use all CRM actors for reactions, match with equal unresolved count
    rng.shuffle(crm_actors)
    rng.shuffle(unresolved_actors)

    # Take up to 13 from each pool for reactions (26 total max)
    n_crm = min(len(crm_actors), 13)
    n_unresolved = n_crm  # 50% match rate
    reaction_actors = crm_actors[:n_crm] + unresolved_actors[:n_unresolved]
    rng.shuffle(reaction_actors)

    reactions = []
    for i, actor in enumerate(reaction_actors):
        reaction_time = post_created + timedelta(
            hours=rng.randint(1, 72),
            minutes=rng.randint(0, 59),
        )
        reactions.append({
            "$URN": f"urn:li:like:(urn:li:share:{post_key},{actor['slug']})",
            "id": f"urn:li:like:{post_key}_{i}",
            "actor": _make_actor_urn(actor["slug"]),
            "actorName": actor["name"],
            "actorHeadline": actor["headline"],
            "actorTitle": actor["title"],
            "actorOrganization": actor["company"],
            "reactionType": "LIKE",
            "created": {"time": _epoch_ms(reaction_time)},
        })
    return reactions


def generate_comments(post_id: str, post_created_ms: int) -> list[dict]:
    """Generate comments for a post with 50% CRM-matched actors."""
    post_key = post_id.split(":")[-1]
    seed = int(hashlib.md5(post_key.encode()).hexdigest()[:8], 16) + 1000
    rng = random.Random(seed)
    post_created = datetime.fromtimestamp(post_created_ms / 1000, tz=UTC)

    pools = _get_post_actors(post_id)
    crm_actors = list(pools["crm"])
    unresolved_actors = list(pools["unresolved"])

    # Use different seed-based shuffle so comments use different mix than reactions
    rng.shuffle(crm_actors)
    rng.shuffle(unresolved_actors)

    # Total comments (top-level + replies), strictly 50% CRM matched
    metrics = POST_METRICS.get(post_id, {})
    target_comments = metrics.get("commentCount", 10)
    n_total = max(6, target_comments)

    # Enforce exact 50/50 split across ALL comments (top-level + replies)
    n_crm_comments = n_total // 2
    n_unresolved_comments = n_total - n_crm_comments

    crm_commenters = crm_actors[:n_crm_comments]
    unresolved_commenters = unresolved_actors[:n_unresolved_comments]

    # Build interleaved list: alternate CRM and unresolved for variety
    all_commenters = []
    for idx in range(max(n_crm_comments, n_unresolved_comments)):
        if idx < n_crm_comments:
            all_commenters.append(crm_commenters[idx])
        if idx < n_unresolved_comments:
            all_commenters.append(unresolved_commenters[idx])
    rng.shuffle(all_commenters)

    comments = []
    top_level_ids = []

    # First n_total - 2 are top-level, last 2 are replies
    n_replies = min(2, n_total - 1)
    n_top = n_total - n_replies

    for i, actor in enumerate(all_commenters[:n_top]):
        comment_time = post_created + timedelta(
            hours=rng.randint(1, 96),
            minutes=rng.randint(0, 59),
        )
        comment_id = f"urn:li:comment:(urn:li:share:{post_key},{i + 1})"
        top_level_ids.append(comment_id)

        comments.append({
            "$URN": comment_id,
            "id": comment_id,
            "actor": _make_actor_urn(actor["slug"]),
            "actorName": actor["name"],
            "actorHeadline": actor["headline"],
            "actorTitle": actor["title"],
            "actorOrganization": actor["company"],
            "message": {"text": rng.choice(COMMENT_TEXTS)},
            "parentComment": None,
            "created": {"time": _epoch_ms(comment_time)},
        })

    # Remaining commenters become replies (maintaining 50/50 ratio)
    for j, actor in enumerate(all_commenters[n_top:n_total]):
        parent_id = rng.choice(top_level_ids)
        reply_time = post_created + timedelta(
            hours=rng.randint(24, 120),
            minutes=rng.randint(0, 59),
        )
        reply_id = f"urn:li:comment:(urn:li:share:{post_key},reply_{j + 1})"

        comments.append({
            "$URN": reply_id,
            "id": reply_id,
            "actor": _make_actor_urn(actor["slug"]),
            "actorName": actor["name"],
            "actorHeadline": actor["headline"],
            "actorTitle": actor["title"],
            "actorOrganization": actor["company"],
            "message": {"text": rng.choice(REPLY_TEXTS)},
            "parentComment": parent_id,
            "created": {"time": _epoch_ms(comment_time)},
        })

    return comments


def get_post_by_urn(post_urn: str) -> dict | None:
    """Look up a post by its full URN or just the identifier suffix."""
    for post in POSTS:
        if post["id"] == post_urn or post["urn"] == post_urn:
            return post
        # Also match by suffix (e.g., "sim_post_001")
        if post_urn.endswith(post["id"].split(":")[-1]):
            return post
    return None
