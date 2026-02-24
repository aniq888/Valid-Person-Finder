"""
query_builder.py
Constructs smart search query variations for a given company + designation.
"""

# Alias mapping from common short forms to full titles
TITLE_ALIASES = {
    "CEO": ["Chief Executive Officer", "CEO"],
    "CFO": ["Chief Financial Officer", "CFO"],
    "CMO": ["Chief Marketing Officer", "CMO"],
    "CTO": ["Chief Technology Officer", "CTO"],
    "COO": ["Chief Operating Officer", "COO"],
    "CRO": ["Chief Revenue Officer", "CRO"],
    "CPO": ["Chief Product Officer", "CPO"],
    "CHRO": ["Chief Human Resources Officer", "CHRO"],
    "CLO": ["Chief Legal Officer", "CLO"],
    "CSO": ["Chief Strategy Officer", "CSO"],
    "FOUNDER": ["Founder", "Co-Founder"],
    "CO-FOUNDER": ["Co-Founder", "Founder"],
    "PRESIDENT": ["President"],
    "CHAIRMAN": ["Chairman", "Executive Chairman"],
    "MD": ["Managing Director", "MD"],
    "VP": ["Vice President", "VP"],
    "DIRECTOR": ["Director"],
    "GM": ["General Manager", "GM"],
    "HEAD": ["Head"],
    "PARTNER": ["Partner", "Managing Partner"],
}


def normalize_designation(designation: str) -> list[str]:
    """
    Given a designation string, return a list of title variants to search.
    Example: 'CEO' -> ['Chief Executive Officer', 'CEO']
    """
    upper = designation.strip().upper()
    for key, variants in TITLE_ALIASES.items():
        if key in upper:
            # Return the original designation plus the alias expansions
            expanded = list(dict.fromkeys([designation] + variants))
            return expanded
    # No alias match — return as-is plus a cleaned version
    return [designation]


def build_queries(company: str, designation: str) -> list[str]:
    """
    Generate 3–5 search query variations for finding the person.
    """
    company = company.strip()
    designation = designation.strip()
    variants = normalize_designation(designation)

    queries = []

    # Variation 1: primary title variant
    queries.append(f'{variants[0]} of "{company}"')

    # Variation 2: full title if available (index 1)
    if len(variants) > 1 and variants[1] != variants[0]:
        queries.append(f'"{company}" {variants[1]}')
    else:
        queries.append(f'"{company}" {variants[0]}')

    # Variation 3: LinkedIn-style
    queries.append(f'"{company}" {variants[0]} LinkedIn')

    # Variation 4: who is the X of company
    queries.append(f'who is the {variants[0]} of {company}')

    # Variation 5: company + person name search
    queries.append(f'{company} {variants[0]} name')

    return queries
