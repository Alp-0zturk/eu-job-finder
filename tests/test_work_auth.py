"""Work-authorisation detection, checked on real posting text.

Every sentence below was taken verbatim from a live job posting in a
1800-posting sample. The label is a hand reading of that sentence:

  R  a restriction on the applicant - the employer will not sponsor, or
     the applicant must already hold the right to work
  F  the employer wants somebody who will never need sponsoring, which
     rules out a time-limited permit such as a UK Graduate visa even
     though it allows work today
  S  the employer offers visa or work-permit sponsorship
  N  neither - most of these mention "sponsor", "visa" or "permit" in a
     sense that has nothing to do with immigration, and are the reason
     this module needs more than a keyword search

Run: python3 tests/test_work_auth.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from work_auth import work_auth_findings  # noqa: E402

CASES = [
    (1, "N", "CV, cover letter, case studies, etc.) using AI-powered tools is only permitted to a limited extent ."),
    (2, "N", "Fully generated application documents created by AI without personal adaptation or review are not permitted."),
    (3, "N", "An agent earns the right to work alone: blind tests against people's verdicts, shadow runs beside the humans, replays of past decisions."),
    (4, "N", "Lunch-Card: Be powerful with delicious energy, daily lunch budget is sponsored."),
    (5, "N", "Canteen: Be powerful with delicious energy, daily lunch budget is sponsored."),
    (6, "R", "We do not sponsor visas."),
    (7, "N", "Where permitted by applicable law, we may also retain your personal data for a limited period after the recruitment process ends in order to consider you for future job opportunities, respond to legal claims, or comply with record-keeping obligations."),
    (8, "N", "li Evidence that you have coached and sponsored people into broader responsibilities, built leadership capability and created clear succession paths."),
    (9, "N", "This may include verification of employment history, education, and, where legally permitted, criminal records."),
    (10, "N", "li Drive customer presence and sponsorship at key Celonis and industry events, serving as a Celonis leader at conferences, webinars, and through published thought leadership."),
    (11, "R", "We do not currently support visa candidates in the US."),
    (12, "R", "You have the right to work in Switzerland."),
    (13, "S", "li p data-renderer-start-pos= 2731 data-local-id= 3c7c84d9e057 Competitive relocation packages and visa sponsorship where necessary for expats ."),
    (14, "R", "You live in and have the right to work in the Netherlands, either through citizenship, residency, or a valid visa."),
    (15, "R", "Residing in and legally permitted to work in Germany or the UK."),
    (16, "N", "li strong Sport Clubs membership: /strong Stay fit with our sponsored sports club memberships (EGYM Wellpass) ."),
    (17, "N", "li span lang= EN-US strong Sport Clubs membership: /strong Stay fit with our sponsored sports club memberships (EGYM Wellpass) /span ."),
    (18, "N", "/ul p And because we understand the value of bringing your full and best self to work, we offer a variety of perks to manage a healthy balance, including flexible time off, wellness resources, and company-sponsored team events."),
    (19, "N", "Serve as an escalation point and executive sponsor on strategic or complex renewals, stepping in to remove roadblocks and protect customer relationships."),
    (20, "R", "Candidates must be authorized to work in the United States for this role."),
    (21, "N", "Advocacy: Turn customers into references and case studies, drive joint PR and event appearances, and set up executive sponsors on both sides."),
    (22, "N", "By then, customer leadership sees you as their go-to partner for AI in their operations, and every strategic account has an executive sponsor on both sides."),
    (23, "N", "What we offer Equity program, so you share in the value we create 30 vacation days plus public holidays Annual learning budget for courses, conferences and resources Company-sponsored Wellpass membership Regular off-sites and team events Let’s make the invisible visible."),
    (24, "N", "What we offer An experienced colleague who mentors you throughout your internship 24 vacation days plus public holidays Company-sponsored Wellpass membership Regular off-sites and team events Let’s make the invisible visible."),
    (25, "N", "What we offer 24 vacation days plus public holidays Company-sponsored Wellpass membership Regular off-sites and team events Let’s make the invisible visible."),
    (26, "N", "What we offer 20 vacation days (based on a 5-day week) plus public holidays Company-sponsored Wellpass membership Regular off-sites and team events Let’s make the invisible visible."),
    (27, "R", "export control regulations, candidates’ eligibility to work at OLIX depends on their most recent citizenship or permanent residency status."),
    (28, "S", "Visa sponsorship and relocation support - We sponsor visas and provide relocation support for candidates moving to join us."),
    (29, "N", "Not permitted : Using AI assistance during conversational interviews."),
    (30, "N", "Permitted : Using AI tooling for take-home assessments."),
    (31, "N", "Act as executive sponsor for the region’s largest customers."),
    (32, "N", "Vous contribuerez aux lancements des produits, services et fonctionnalités, et proposerez des actions visant à augmenter et pérenniser les usages."),
    (33, "N", "Participation in E-Verify does not limit your right to work and verification will only be completed after you become an employee with Parloa."),
    (34, "N", "· Accompagner les Chef.fe .s de projet en Développement et les Développeurs Nouveaux Projets dans leurs missions et se familiariser avec les démarches de sécurisation foncière, de développement de projets et de permitting sous leurs supervisions."),
    (35, "S", "Relocation assistance is provided for those willing to relocate including visa sponsorship where applicable."),
    (36, "R", "li Fluent English plus French or German (both is a plus); eligible to work in Switzerland."),
    (37, "N", "Stakeholder management multi-threading: building and maintaining relationships across the whole account, from hands-on specialists to executive sponsors, so no relationship rests on a single contact."),
    (38, "R", "You have a valid work permit for the Netherlands or EU citizenship."),
    (39, "S", "We provide full support with visa processes, making your transition smooth and hassle-free!"),
    (40, "S", "Family : Visa sponsorship for your partner and children under 18."),
    (41, "S", "li strong Visa sponsorship: /strong we sponsor visas for the right candidates and help you move to Amsterdam."),
    (42, "R", "The right to work in the Netherlands."),
    (43, "R", "Visa: we can't offer visa sponsorship or relocation support for this role."),
    (44, "N", "li strong Stakeholder Management: /strong Cultivate powerful executive sponsorship across core business units to champion transformation programs."),
    (45, "N", "Expert at mobilizing VP/Director-level sponsorship."),
    (46, "N", "Product Development Execution Sponsor early-stage exploration, ideation and validation of new product concepts and formats, balancing innovation with feasibility and commercial viability."),
    (47, "R", "We cannot offer sponsorship to overseas workers."),
    (48, "R", "Please note that we require that all candidates are able to demonstrate their eligibility to work in the UK."),
    (50, "R", "Sponsorship: We are unable to provide employment sponsorship for this role."),
    (51, "N", "Map the people and teams involved in buying decisions, including business-unit leads, influencers, technical stakeholders, procurement and executive sponsors."),
    (52, "R", "p em Please note this is a UK based role and requires individuals to have the right to work in this location /em nbsp; ."),
    (53, "R", "p span data-contrast= auto Please note this is a UK-based role and requires individuals to have the right to work in this location."),
    (54, "N", "li Collaborate with local partners to coordinate internal employee mobility (including international transfers, visas, tax matters) and to align / streamline internal processes ."),
    (55, "N", "You ll sit with executive sponsors, surface the highest-value use cases, turn them into tightly scoped projects, then stay accountable for the outcome, working with the FDE."),
    (56, "N", "ul li Partner with customer executive sponsors to scope FDE projects — translating ambiguous business problems into concrete, time-boxed deliverables with clear ROI ."),
    (57, "N", "li Monitor technical feasibility throughout delivery, adjusting scope with the sponsor when constraints emerge rather than letting engagements drift ."),
    (58, "N", "li Translate between business outcomes and technical implementation in both directions — for the sponsor and for the build team ."),
    (59, "R", "Nous ne pouvons pas proposer de sponsoring de visa, mais nous étudions cette possibilité poste par poste, alors n’hésitez pas à consulter régulièrement notre site carrières pour découvrir de futures opportunités."),
    (60, "R", "Candidates must reside in and be authorized to work in that location."),
    (61, "R", "🌍 How we work Location: You must be legally eligible to work from France."),
    (62, "N", "Amazing office space at our Paris HQ or sponsored co-working hubs in Bordeaux, Marseille, Lyon, Annecy, Nantes or Biarritz."),
    (63, "N", "Amazing office space at our Paris HQ or sponsored co-working hubs in Bordeaux, Marseille, Lyon or Annecy."),
    (64, "N", "Amazing office space at our Paris HQ or sponsored co-working hubs in Bordeaux, Bordeaux or Marseille."),
    (65, "N", "Amazing office space at our HQ, sponsored co-working hubs or a full-remote experience with home office equipment sponsorship, we want you to live where you’re the happiest."),
    (66, "R", "Arbeitserlaubnis: EU-Pass oder eine gültige Arbeitserlaubnis für Griechenland."),
    (67, "R", "Work Eligibility: EU Passport or a valid legal work permit for Greece."),
    (68, "R", "p Applicants must be authorized to work in the country in which they apply and will be required to provide proof of employment eligibility as a condition of hire."),
    (69, "N", "Découvrez nos réalisations : https://realestate.achmedia.fr/films Vos missions Pour ses productions de l'hiver 2026/2027 à Genève, AchMedia recherche de nouveaux visages pour des shootings photo et des tournages vidéo."),
    (70, "N", "br br We retain your personal information for the duration of the recruitment process and for up to 3 years thereafter, unless you request deletion sooner or a longer retention period is required or permitted by law."),
    (71, "S", "Global Talent, Local Support : If you're relocating from abroad, we provide full support throughout the visa process to ensure a smooth transition."),
    (72, "N", "You frame the ambition with the executive sponsor, architect the enterprise ontology and the agentic approach, and guide the team that builds it."),
    (73, "N", "HR-Compliance: Du prüfst Arbeits- und Aufenthaltserlaubnisse, hältst ablaufende Nachweise nach und bist Ansprechperson für Krankenkassen, Agentur für Arbeit und BG Verkehr."),
    (74, "R", "h3 strong Additional Information /strong /h3 p This position is NOT eligible for Visa sponsorship."),
    (75, "N", "li Industry Influence amp; Thought Leadership - Represent Nearform with client executives and at industry level, and sponsor your Technical Directors open-source and thought-leadership work."),
    (76, "N", "/ul h3 strong About the team /strong /h3 p The Global Events team runs internal, customer-facing, and sponsored events."),
    (77, "N", "This would include verification of right to work, criminal record, credit history, social media and professional reference checks How long will the process take?"),
    (78, "S", "Visa sponsorship and relocation support if you're joining from abroad."),
    (79, "R", "Must have the right to work in the UK."),
    (80, "S", "p strong data-stringify-type= bold Visa sponsorship: /strong nbsp;We do sponsor visas!"),
    (82, "S", "But if we make you an offer, we will make every reasonable effort to get you a visa, and we retain an immigration lawyer to help with this."),
    (83, "N", "p • Act as the technical lead throughout an engagement, guiding customer sponsors, business users, technical teams and HSO colleagues towards successful delivery."),
    (84, "N", "Piloter les campagnes sponsorisées (social paid) avec l'agence d'acquisition digitale : angles, briefs et déclinaisons d'environ 50 créas par mois."),
    (85, "R", "You are based in France most of the time but occasionally travelling also to other EU countires, open to up to 60% travel for customer visits, training, commissioning, and troubleshooting, and have valid authorization to work in France."),
    (86, "N", "li Support the review, evaluation and compliant administration of independent medical education grants, scientific sponsorships and related third-party contracting, partnering with Legal, Compliance and Finance to ensure appropriate governance and documentation ."),
    (87, "N", "li Experience managing external vendors/agencies and navigating MLR review processes; familiarity with grants, sponsorships, or contracting processes is an advantage ."),
    (88, "N", "Run monthly payroll and social insurance, onboard new joiners to both, and own work permit renewals."),
    (89, "R", "Work authorisation: Swiss or EU/EFTA citizenship, or a valid Swiss work permit, is required."),
    (90, "N", "li Involvement in a direct TARGET, RTGS or TIPS onboarding, or in running Visa or Mastercard programme operations."),
    (91, "R", "/em br em Please note that Cast AI nbsp; /em u em does not /em /u em provide any form of visa sponsorship/work permit."),
    (92, "N", "li Employee Assistance Program through Aetna Resources for Living: Flexport provides an employer-sponsored program at no cost to you and your household members ."),
    (93, "R", "We do not offer visa sponsorship or assistance."),
    (94, "R", "We are only able to accept applications for those based in the NL and have sponsorship to live and work in the NL #LI-Hybrid nbsp; ."),
    (95, "S", "We can sponsor visas, if you are already based in the Netherlands ."),
    (96, "N", "You must be eligible to work on defence-related projects and, where required, obtain a security clearance."),
    (97, "N", "Given the nature of SE3's work in the defence sector, candidates must be eligible to work on defence-related projects and, where required, obtain the relevant security clearance."),
    (98, "R", "Please note that we currently do not offer visa sponsorship, so we’re only able to consider candidates who already have a valid work permit."),
    (99, "N", "p em Some roles may also require legal eligibility to work in a firearms environment."),
    (100, "S", "li Right to work in the UAE, or able to obtain a UAE residence visa sponsored by Anduril ."),
    (101, "S", "visas for extended stays (Anduril will support the visa process) ."),
    (102, "N", "The role You'll be responsible for managing and growing a portfolio of sponsors across our international conferences, building long-term relationships with senior decision-makers and driving sponsorship revenue."),
    (103, "N", "This is a high-performance B2B sales role with a strong focus on sponsor retention, renewals and account growth, alongside identifying and closing new sponsorship opportunities."),
    (104, "N", "What you'll do Manage and retain sponsors: Build strong, long-term relationships with an existing portfolio of sponsors, driving renewals and repeat business."),
    (105, "N", "Grow existing accounts: Identify opportunities to upsell, cross-sell and increase sponsorship revenue within your portfolio."),
    (106, "N", "Drive new business: Identify, pitch and close new sponsorship opportunities to expand our client base."),
    (107, "N", "Deliver exceptional partnerships: Work closely with our content and delivery teams to ensure sponsors receive a high-quality experience and see value in their partnerships."),
    (108, "R", "You must have the right to work in the UK ."),
    (109, "R", "Professional fluency in English and authorization to work in the UK."),
    (110, "R", "Applicants must have legal authorization to work in the country of application."),
    (111, "R", "Applicants must have legal authorization to work in the UK."),
    (112, "R", "Note: For this position, we can only consider candidates who already hold a permanent work and residence permit for France."),
    (113, "R", "Fluent French (required) and professional English Location work authorization: this internship is available only in France."),
    (114, "R", "Please apply only if you have the required work authorization to complete the internship for its full duration."),
    (115, "N", "Amazing office space at our Paris HQ or sponsored co-working hubs in Madrid, Barcelona or Brussels All the tools you need ."),
    (116, "R", "li p data-renderer-start-pos= 7038 data-local-id= 796a2b63 You must be legally eligible to work in the country you apply for."),
    (117, "N", "ul li Sponsor engagements run day to day by Engagement Managers, with multidisciplinary teams of consultants, data scientists and data/AI engineers."),
    (118, "N", "ul li Sponsor and oversee engagements run day to day by Engagement Managers, with multidisciplinary teams of consultants, data scientists and data/AI engineers, and ensure the quality of what we deliver."),
    (119, "R", "Please note that candidates must be authorised to work in the country where the position is based at the time of application."),
    (120, "R", "p For US based roles only, please note the Company may not be able to employ candidates for this role who have United States work authorization related to certain U.S."),
    (122, "N", "Develop space and utilization concepts and coordinate feasibility, planning, and permitting activities with external architects and specialist planners."),
    (123, "R", "EU work permit required."),
    (124, "N", "Fundierte Erfahrung mit Amazon PPC (Sponsored Products, Brands, Display) und Budgetsteuerung."),
    (125, "N", "Sponsored Ads) auf, steuerst Budgets effizient aus und optimierst kontinuierlich auf ROAS, ACoS und Umsatz."),
    (126, "R", "Residing in and legally permitted to work in the EU."),
    (127, "N", "Continuous training programs and sponsored certifications."),
    (128, "F", "To apply for this job you must have the legal right to work in the UK without sponsorship now or in the future Find Jobs in United Kingdom on Arbeitnow"),
    (129, "F", "Unfortunately, we are unable to offer sponsorship for this position at this time, including to those on Graduate Visas."),
    (130, "N", "Please keep an eye out on our Careers page for any updates regarding sponsorship."),
    (131, "N", "li Experienced leading interactions with Study Teams and Sponsor nbsp; ."),
    (132, "R", "p span data-teams= true strong span data-olk-copy-source= MessageBody Candidates must be legally authorized to work in the country of employment without employer sponsorship."),
    (133, "N", "To help make a change, we sponsor bright women from disadvantaged backgrounds through their university degrees in science and mathematics."),
    (134, "R", "Job Title: Product Specialist Location : London / Bristol / Edinburgh UK (Hybrid) Term: 12 months FTC Salary : £47,200 - £59,000 Team : Kaluza Product Specialists (KPS), Product Tech Operations This role can be located in London, Bristol or Edinburgh, and requires existing right to work in the UK."),
    (135, "R", "At this time, we are not able to offer visa sponsorship for this role."),
    (138, "N", "You will be the DACH or Nordics people operations expert — the person the team turns to for German, Austrian, Swiss, Swedish employment law, contracts, benefits, payroll, right-to-work, and visa sponsorship."),
    (139, "N", "That said, we are open to candidates based elsewhere in Europe — Amsterdam, the Netherlands, Germany, or any other location — provided you bring super strong, demonstrable experience in DACh or Nordics region: employment law, contracts, benefits, payroll, right-to-work, and business sponsorships."),
    (140, "N", "Target accounts have an SAP programme in trouble, a greenfield S/4HANA decision ahead, or a sponsor who needs a value creation plan fast."),
    (141, "N", "Fullstory offers sponsored benefit packages for US-based Fullstorians, and supplemental coverage options for international Fullstorians."),
    (142, "N", "Au sein des équipes Global Real World Evidence, vous assurerez le pilotage des activités Data Management sur des études observationnelles et projets RWE tout en supervisant les partenaires externes."),
    (143, "N", "Garantir la conformité aux procédures du sponsor et aux standards qualité."),
    (144, "N", "ul li Assurer un environnement de travail sûr et sain, visant le “zéro accident” ."),
    (145, "N", "ul li strong Déployez des stratégies performantes : /strong Vous piloterez des campagnes multi-leviers (Affiliation, Lead Generation, SMS, Retargeting, Email, Brand Content, Social shopping) en visant des résultats quantifiables et une rentabilité optimale."),
    (146, "N", "Une double approche modélisation/expérience est envisagée ici."),
    (147, "N", "L'opportunité Rejoins notre équipe en tant que représentant(e) commercial(e) et deviens l'un des visages de la révolution digitale du secteur."),
    (148, "R", "p em All candidates must be legally authorized to work for any company in the country where this position is located without sponsorship."),
    (149, "S", "NOTE: We sponsor B permits for EU/EFTA residents & Claude Max subscription 🔥 If you think AI is a gimmick, this role isn't for you."),
    (150, "N", "The Senior CRA builds strong relationships with sponsors and sites, serving as a key point of contact throughout the study."),
    (151, "N", "(Lead CRA, if assigned) Oversee monitoring on complex studies; develop study-specific monitoring documents (e.g., CMP, deviation plan, report templates); finalize visit reports; train/coordinate CRAs; act as primary clinical monitoring contact for PM/Sponsor and handle CRA escalations."),
]

RESTRICTION = {"no_future_sponsorship", "no_sponsorship", "local_auth"}


# Sentences from a wider scan: 8,997 postings across every source the
# engine reads, not just one aggregator. These are what made the English-
# only patterns visibly insufficient - a third of the European results
# come from Sweden's national job bank. The third field names the kind
# expected, because here the distinction between a permit requirement, a
# nationality requirement and an offer of help is the point.
EXTRA_CASES = [
    ("R", "Kunskap om Git, Docker, Kubernetes och Airflow. Svenskt medborgarskap samt godkänd säkerhetsprövning.", "nationality_required"),
    ("R", "Deutsche Staatsangehörigkeit ist erforderlich.", "nationality_required"),
    ("S", "A relocation package with visa support for those who need it.", "sponsorship"),
    ("S", "You can count on the visa support from our talent support team, a relocation package, interest-free newcomer loan.", "sponsorship"),
    ("R", "Vi kan i nuläget inte hjälpa till med flytt eller arbetstillstånd/visum för Sverige.", "no_sponsorship"),
    ("R", "Vi kan för närvarande inte hjälpa till med flytt eller med arbetstillstånd/visum för Sverige.", "no_sponsorship"),
    ("R", "Uvvo unterstützt aktuell nicht bei der Beantragung von Visa oder Arbeitserlaubnissen.", "no_sponsorship"),
    ("R", "Dein Profil Fließendes Deutsch Wohnsitz in München oder Umgebung und gültige Arbeitserlaubnis Mindestens 1 Jahr Berufserfahrung in der Softwareentwicklung", "local_auth"),
    ("R", "Besonders relevant sind Kandidaten, die bereits in Deutschland sind oder über eine gültige Arbeitserlaubnis verfügen.", "local_auth"),
    ("R", "Mobilité: disponibilité pour des rendez vous réguliers dans toute la Suisse. Autorisation de travail valable pour la Suisse", "local_auth"),
    ("R", "Ce poste est ouvert aux candidat(e)s de nationalité suisse ou européenne (UE/AELE), ou titulaires d'un permis de travail valable pour la Suisse.", "local_auth"),
    ("N", "Sprachzertifikate und Unterlagen zur Aufenthalts- und Arbeitserlaubnis können gerne mit eingereicht werden. Wir freuen uns auf Dich!", None),
    ("N", "Nachweise über Deine Aufenthalts- und Arbeitserlaubnis kannst Du selbstverständlich freiwillig beifügen.", None),
    ("N", "HR-Compliance: Du prüfst Arbeits- und Aufenthaltserlaubnisse, hältst ablaufende Nachweise nach und bist Ansprechperson für Krankenkassen.", None),
    ("N", "We're a team of more than 1,000 Trainliners from over 50 nationalities, working across London, Paris and Madrid.", None),
    ("N", "We do not discriminate on the basis of race, colour, nationality, ethnic or national origin, age or sex.", None),
    ("N", "Opportunity to work with a great team of 15+ nationalities in our English-speaking office.", None),
]


def check_extra():
    failures = []
    for label, sentence, kind in EXTRA_CASES:
        kinds = {k for k, _ in work_auth_findings(sentence)}
        if label == "N":
            ok = not kinds
        else:
            ok = kind in kinds
        if not ok:
            failures.append((label, kind, sorted(kinds), sentence))
    for label, kind, got, sentence in failures:
        print(f"FAIL extra want={label}/{kind} got={got or ['-']}")
        print(f"      {sentence[:160]}")
    print(f"{len(EXTRA_CASES) - len(failures)}/{len(EXTRA_CASES)} "
          f"multilingual cases passed")
    return len(failures)


def main():
    failures = []
    for idx, label, sentence in CASES:
        kinds = {k for k, _ in work_auth_findings(sentence)}
        if label == "R":
            ok = bool(kinds & RESTRICTION)
        elif label == "F":
            ok = "no_future_sponsorship" in kinds
        elif label == "S":
            ok = "sponsorship" in kinds
        else:
            ok = not kinds
        if not ok:
            failures.append((idx, label, sorted(kinds), sentence))
    for idx, label, kinds, sentence in failures:
        print(f"FAIL #{idx} want={label} got={kinds or ['-']}")
        print(f"      {sentence[:160]}")
    print(f"\n{len(CASES) - len(failures)}/{len(CASES)} passed")
    extra_failures = check_extra()
    return 1 if (failures or extra_failures) else 0


if __name__ == "__main__":
    sys.exit(main())
