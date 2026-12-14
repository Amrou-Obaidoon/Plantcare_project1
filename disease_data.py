"""Seed content for the disease knowledge base (FR5, FR7, UC05, UC07).

Each category maps a model class label to a description and a set of
treatment recommendations covering chemical, biological and mechanical /
cultural options plus long-term prevention advice.
"""

DISEASE_CATEGORIES = [
    {
        "name": "Healthy Plant",
        "label": "HEALTHY",
        "type": "Healthy",
        "severity": "None",
        "description": (
            "The leaf shows uniform green pigmentation, turgid tissue and no visible "
            "lesions, chlorosis, necrosis or pest colonies. No disease management is "
            "required; continue routine care."
        ),
        "treatments": [
            {
                "type": "Chemical",
                "instructions": (
                    "No chemical treatment is required. Avoid preventive pesticide "
                    "applications, which can harm beneficial insects and encourage "
                    "resistance."
                ),
                "prevention": (
                    "Re-inspect new plants before placing them near healthy ones and "
                    "disinfect pruning tools between plants."
                ),
            },
            {
                "type": "Biological",
                "instructions": (
                    "Maintain a healthy root microbiome with a balanced, compost-based "
                    "potting mix and avoid over-fertilising, which softens new growth."
                ),
                "prevention": (
                    "Keep the plant in a well-ventilated spot and dust leaves monthly so "
                    "stomata stay open."
                ),
            },
            {
                "type": "Mechanical",
                "instructions": (
                    "Continue the current watering schedule, checking the top 2-3 cm of "
                    "substrate for dryness before watering, and rotate the pot weekly for "
                    "even light exposure."
                ),
                "prevention": (
                    "Photograph the plant monthly and compare against this baseline to "
                    "catch early changes."
                ),
            },
        ],
    },
    {
        "name": "Fungal Leaf Spot",
        "label": "FUNGAL_LEAF_SPOT",
        "type": "Fungal",
        "severity": "High",
        "description": (
            "Brown to black circular lesions, often with concentric rings or a yellow "
            "halo, expanding from the leaf margins. Caused by fungi such as Alternaria, "
            "Cercospora or Colletotrichum and spread by splashing water and high humidity."
        ),
        "treatments": [
            {
                "type": "Chemical",
                "instructions": (
                    "Apply a copper-based fungicide or chlorothalonil at the label rate, "
                    "covering both leaf surfaces. Repeat every 7-10 days for 3 applications. "
                    "Do not harvest edible leaves within the labelled pre-harvest interval."
                ),
                "prevention": (
                    "Rotate active ingredients between seasons to prevent fungicide "
                    "resistance."
                ),
            },
            {
                "type": "Biological",
                "instructions": (
                    "Spray Bacillus subtilis or Trichoderma-based biocontrol weekly in the "
                    "early evening, when UV exposure is low, to colonise the leaf surface "
                    "before the pathogen does."
                ),
                "prevention": (
                    "Apply a mulch layer to stop soil-borne spores splashing onto lower "
                    "leaves."
                ),
            },
            {
                "type": "Mechanical",
                "instructions": (
                    "Remove and bin (do not compost) all spotted leaves, cutting 1 cm into "
                    "healthy tissue. Stop overhead watering and improve air movement around "
                    "the canopy."
                ),
                "prevention": (
                    "Space plants so leaves dry within 2 hours of watering and water at the "
                    "soil line in the morning."
                ),
            },
        ],
    },
    {
        "name": "Powdery Mildew",
        "label": "POWDERY_MILDEW",
        "type": "Fungal",
        "severity": "Medium",
        "description": (
            "A white to grey powdery coating on the upper leaf surface, curling young "
            "leaves and stunting growth. Favoured by warm days, cool nights and stagnant "
            "air rather than by free water on the leaves."
        ),
        "treatments": [
            {
                "type": "Chemical",
                "instructions": (
                    "Apply a sulphur or potassium-bicarbonate spray at the first sign of "
                    "colonies, repeating after 7 days. Avoid sulphur above 30 degrees C or "
                    "within 2 weeks of an oil spray."
                ),
                "prevention": (
                    "Choose mildew-resistant cultivars where available and avoid excess "
                    "nitrogen, which produces soft susceptible growth."
                ),
            },
            {
                "type": "Biological",
                "instructions": (
                    "Use a biofungicide containing Ampelomyces quisqualis, a hyperparasite "
                    "of powdery mildew, or spray a 1:10 diluted milk solution weekly as a "
                    "low-cost suppressant."
                ),
                "prevention": (
                    "Introduce airflow with a small fan in indoor growing spaces and keep "
                    "humidity below 70%."
                ),
            },
            {
                "type": "Mechanical",
                "instructions": (
                    "Wipe affected leaves with a damp cloth to remove spores, then prune "
                    "the most heavily coated shoots. Do not shake plants, which spreads "
                    "spores through the air."
                ),
                "prevention": (
                    "Water in the morning and avoid crowding pots so the canopy dries "
                    "quickly."
                ),
            },
        ],
    },
    {
        "name": "Bacterial Leaf Blight",
        "label": "BACTERIAL_BLIGHT",
        "type": "Bacterial",
        "severity": "High",
        "description": (
            "Water-soaked, dark green to brown lesions that spread along the veins, often "
            "with a yellow margin and a sour smell. Caused by Xanthomonas or Pseudomonas "
            "species and spreads rapidly through splashing water and contaminated tools."
        ),
        "treatments": [
            {
                "type": "Chemical",
                "instructions": (
                    "There is no curative bactericide for home growers. Apply a copper "
                    "hydroxide spray only to protect uninfected leaves, at label rate, and "
                    "discard plants with systemic spread."
                ),
                "prevention": (
                    "Never reuse copper spray on the same plant for more than two "
                    "consecutive seasons; copper accumulates in soil."
                ),
            },
            {
                "type": "Biological",
                "instructions": (
                    "Apply a Pseudomonas fluorescens or Bacillus-based biocontrol to "
                    "healthy foliage every 10 days to occupy leaf niches and trigger "
                    "induced systemic resistance."
                ),
                "prevention": (
                    "Keep a dedicated pair of scissors for suspect plants and sterilise "
                    "them with 70% alcohol between cuts."
                ),
            },
            {
                "type": "Mechanical",
                "instructions": (
                    "Isolate the plant immediately, remove affected leaves with sterile "
                    "tools, and dispose of them in sealed waste. Do not mist the plant and "
                    "do not let runoff from it reach other pots."
                ),
                "prevention": (
                    "Quarantine every new plant for 14 days and avoid overhead irrigation."
                ),
            },
        ],
    },
    {
        "name": "Pest Infestation (Aphids / Spider Mites)",
        "label": "PEST_DAMAGE",
        "type": "Pest",
        "severity": "Medium",
        "description": (
            "Stippled, bronzed or puckered leaves with tiny puncture marks, sticky honeydew "
            "and fine webbing on the undersides. Caused by sap-sucking insects such as "
            "aphids, thrips and two-spotted spider mites."
        ),
        "treatments": [
            {
                "type": "Chemical",
                "instructions": (
                    "For heavy infestations apply an insecticidal soap or horticultural oil "
                    "thoroughly to leaf undersides, repeating every 5-7 days for three "
                    "rounds. Avoid broad-spectrum sprays while pollinators are active."
                ),
                "prevention": (
                    "Alternate modes of action so the population does not develop "
                    "resistance."
                ),
            },
            {
                "type": "Biological",
                "instructions": (
                    "Release predatory mites (Phytoseiulus persimilis) for spider mites or "
                    "ladybird larvae for aphids. Keep the area free of ants, which protect "
                    "aphid colonies."
                ),
                "prevention": (
                    "Grow flowering companion plants nearby to shelter natural enemies."
                ),
            },
            {
                "type": "Mechanical",
                "instructions": (
                    "Wash the plant with a firm jet of room-temperature water, focusing on "
                    "leaf undersides, then wipe with a damp cloth. Remove and bin the most "
                    "heavily infested leaves."
                ),
                "prevention": (
                    "Inspect leaf undersides weekly and raise humidity above 60% to slow "
                    "spider mite reproduction."
                ),
            },
        ],
    },
    {
        "name": "Nutrient Deficiency (Nitrogen / Iron Chlorosis)",
        "label": "NUTRIENT_DEFICIENCY",
        "type": "Nutrient Deficiency",
        "severity": "Medium",
        "description": (
            "Uniform or interveinal yellowing with veins remaining green, starting on older "
            "leaves for nitrogen and on new leaves for iron. Growth slows and leaves may "
            "drop prematurely despite adequate watering."
        ),
        "treatments": [
            {
                "type": "Chemical",
                "instructions": (
                    "Apply a balanced liquid fertiliser at half strength for nitrogen "
                    "deficiency, or chelated iron (Fe-EDDHA) drench for interveinal "
                    "chlorosis. Reapply after 14 days only if new growth stays pale."
                ),
                "prevention": (
                    "Feed monthly during active growth and flush the substrate every 3 "
                    "months to prevent salt build-up."
                ),
            },
            {
                "type": "Biological",
                "instructions": (
                    "Top-dress with worm castings or a slow-release organic fertiliser and "
                    "water in a compost-tea extract to support nutrient-cycling microbes."
                ),
                "prevention": (
                    "Refresh 20% of the potting mix each spring to restore organic matter."
                ),
            },
            {
                "type": "Mechanical",
                "instructions": (
                    "Check and correct soil pH (target 6.0-6.8 for most houseplants), since "
                    "nutrients are locked up outside this range. Repot root-bound plants "
                    "into one pot size larger."
                ),
                "prevention": (
                    "Water deeply but less often so nutrients are not flushed away, and "
                    "avoid letting the pot sit in drainage water."
                ),
            },
        ],
    },
    {
        "name": "Overwatering / Root Stress",
        "label": "OVERWATERING",
        "type": "Environmental Stress",
        "severity": "High",
        "description": (
            "Yellowing lower leaves, soft or mushy stems, wilting despite wet soil and a "
            "sour smell from the substrate. Caused by waterlogged roots deprived of oxygen "
            "and vulnerable to root-rot pathogens."
        ),
        "treatments": [
            {
                "type": "Chemical",
                "instructions": (
                    "If root rot is confirmed, drench with a phosphonate or Trichoderma "
                    "root fungicide after repotting. Do not fertilise until new growth "
                    "appears."
                ),
                "prevention": (
                    "Never let pots stand in saucers of water and empty decorative sleeves "
                    "after watering."
                ),
            },
            {
                "type": "Biological",
                "instructions": (
                    "Inoculate the fresh substrate with mycorrhizae or Bacillus subtilis "
                    "to out-compete rot organisms and help the plant re-establish roots."
                ),
                "prevention": (
                    "Use a chunky, free-draining mix (bark, perlite, coco coir) rather than "
                    "dense garden soil."
                ),
            },
            {
                "type": "Mechanical",
                "instructions": (
                    "Stop watering immediately, remove the pot from any standing water, "
                    "and let the substrate dry to 3 cm depth. If stems are mushy, unpot, "
                    "trim brown roots with sterile scissors and repot into fresh mix in a "
                    "pot with drainage holes."
                ),
                "prevention": (
                    "Water only when the top 2-3 cm is dry and confirm every pot has a "
                    "drainage hole."
                ),
            },
        ],
    },
    {
        "name": "Viral Mosaic Infection",
        "label": "VIRAL_MOSAIC",
        "type": "Viral",
        "severity": "High",
        "description": (
            "Mottled light and dark green patches, leaf distortion, mosaic patterning and "
            "stunted growth. Spread by aphids, thrips and contaminated sap on tools; there "
            "is no chemical cure once a plant is infected."
        ),
        "treatments": [
            {
                "type": "Chemical",
                "instructions": (
                    "No viricide exists for home growers. Use insecticidal soap only to "
                    "control the vector insects that spread the virus, and never propagate "
                    "from an infected plant."
                ),
                "prevention": (
                    "Buy certified virus-free stock and isolate any plant showing mosaic "
                    "symptoms."
                ),
            },
            {
                "type": "Biological",
                "instructions": (
                    "Support plant vigour with balanced nutrition and biocontrol agents for "
                    "vector insects, but note that these do not eliminate the virus."
                ),
                "prevention": (
                    "Encourage predators of aphids and thrips so vector populations stay "
                    "low."
                ),
            },
            {
                "type": "Mechanical",
                "instructions": (
                    "Remove and destroy the infected plant in sealed waste. Disinfect all "
                    "tools, pots and surfaces it touched with 70% alcohol or a 10% bleach "
                    "solution, and wash hands before handling other plants."
                ),
                "prevention": (
                    "Quarantine new plants for 2-3 weeks and control weeds that can harbour "
                    "the virus."
                ),
            },
        ],
    },
    {
        "name": "Environmental Stress (Sunburn / Cold Shock)",
        "label": "ENVIRONMENTAL_STRESS",
        "type": "Environmental Stress",
        "severity": "Low",
        "description": (
            "Bleached or papery patches on sun-exposed leaves, or dark, water-soaked and "
            "curled foliage after cold drafts. Non-infectious damage caused by sudden "
            "changes in light, temperature or humidity."
        ),
        "treatments": [
            {
                "type": "Chemical",
                "instructions": (
                    "No chemical treatment is needed. Avoid leaf-shine products on damaged "
                    "leaves, which can worsen sunburn by concentrating light."
                ),
                "prevention": (
                    "Acclimatise plants to brighter positions over 7-10 days instead of "
                    "moving them straight into direct sun."
                ),
            },
            {
                "type": "Biological",
                "instructions": (
                    "Apply a seaweed extract drench to reduce transplant and temperature "
                    "stress and support recovery of new growth."
                ),
                "prevention": (
                    "Keep plants away from air-conditioning vents, radiators and draughty "
                    "windows."
                ),
            },
            {
                "type": "Mechanical",
                "instructions": (
                    "Move the plant to bright, indirect light at 18-26 degrees C, trim "
                    "bleached leaves only once new growth appears, and avoid watering cold "
                    "substrate."
                ),
                "prevention": (
                    "Use a sheer curtain to diffuse strong afternoon sun and check the "
                    "temperature range of the room."
                ),
            },
        ],
    },
]

DEFAULT_ADMIN = "admin"

# Fallback advisory used when a class is missing from the knowledge base (UC05 exception).
GENERIC_ADVICE = (
    "No specific knowledge-base entry matches this result. Isolate the plant, "
    "remove severely affected leaves with sterile tools, keep the substrate evenly "
    "moist but not wet, and consult a horticulturist before applying any chemical "
    "treatment."
)
