"""
Configuration constants and distributions for mock data generation.
"""

from datetime import date

# ============================================================================
# VOLUME CONFIGURATION
# ============================================================================

NUM_PRODUCTS = 600
NUM_CUSTOMERS = 600
NUM_ORDERS = 2200
AVG_ITEMS_PER_ORDER = 2.5  # Results in ~5500 line items total

# ============================================================================
# DATE RANGE
# ============================================================================

START_DATE = date(2024, 1, 1)
END_DATE = date(2026, 2, 10)

# ============================================================================
# BUSINESS SCENARIO DISTRIBUTIONS
# ============================================================================

# Customer segmentation
HIGH_RETURNER_PCT = 0.15           # 15% of customers will be high returners
LOYAL_CUSTOMER_PCT = 0.20          # 20% of customers will have 10+ orders
ONE_TIME_BUYER_PCT = 0.50          # 50% of customers will have exactly 1 order
# Remaining 30% are "occasional" buyers (2-9 orders)

# Order patterns
VOUCHER_USAGE_PCT = 0.40           # 40% of orders will have vouchers
CANCELLATION_RATE = 0.05           # 5% of orders will be cancelled
RETURN_RATE_NORMAL = 0.10          # Normal customers: 10% return rate
RETURN_RATE_HIGH = 0.65            # High returners: 65% return rate

# Product patterns
DISCOUNT_PRODUCT_PCT = 0.10        # 10% of products on sale (have discount price)

# ============================================================================
# PRODUCT CATEGORIES (LLM-style taxonomy)
# ============================================================================

CATEGORIES = {
    'top': [
        'Electronics',
        'Clothing',
        'Home & Garden',
        'Sports & Outdoors',
        'Books & Media',
        'Health & Beauty',
        'Toys & Games'
    ],
    'medium': {
        'Electronics': ['Laptops', 'Smartphones', 'Tablets', 'Accessories', 'Audio', 'Gaming'],
        'Clothing': ['Men', 'Women', 'Kids', 'Shoes', 'Accessories'],
        'Home & Garden': ['Furniture', 'Kitchen', 'Bedding', 'Decor', 'Tools', 'Garden'],
        'Sports & Outdoors': ['Fitness', 'Cycling', 'Camping', 'Winter Sports', 'Water Sports'],
        'Books & Media': ['Books', 'E-Books', 'Music', 'Movies', 'Games'],
        'Health & Beauty': ['Skincare', 'Makeup', 'Fragrances', 'Hair Care', 'Supplements'],
        'Toys & Games': ['Board Games', 'Action Figures', 'Puzzles', 'Building Sets', 'Dolls']
    },
    'sub': {
        # Electronics
        'Laptops': ['Gaming Laptops', 'Business Laptops', 'Ultrabooks', '2-in-1 Laptops'],
        'Smartphones': ['Android Phones', 'iPhones', 'Budget Phones', 'Flagship Phones'],
        'Tablets': ['iPads', 'Android Tablets', 'E-Readers', 'Drawing Tablets'],
        'Accessories': ['Chargers', 'Cases', 'Screen Protectors', 'Cables', 'Adapters'],
        'Audio': ['Headphones', 'Speakers', 'Earbuds', 'Microphones'],
        'Gaming': ['Consoles', 'Controllers', 'Gaming Keyboards', 'Gaming Mice'],

        # Clothing
        'Men': ['T-Shirts', 'Jeans', 'Jackets', 'Suits', 'Activewear'],
        'Women': ['Dresses', 'Tops', 'Pants', 'Skirts', 'Activewear'],
        'Kids': ['Boys Clothing', 'Girls Clothing', 'Baby Clothing', 'School Uniforms'],
        'Shoes': ['Sneakers', 'Boots', 'Sandals', 'Formal Shoes', 'Slippers'],

        # Home & Garden
        'Furniture': ['Sofas', 'Tables', 'Chairs', 'Beds', 'Storage'],
        'Kitchen': ['Cookware', 'Appliances', 'Utensils', 'Bakeware', 'Storage'],
        'Bedding': ['Sheets', 'Comforters', 'Pillows', 'Blankets'],
        'Decor': ['Wall Art', 'Lighting', 'Rugs', 'Curtains', 'Plants'],
        'Tools': ['Power Tools', 'Hand Tools', 'Tool Sets', 'Storage'],
        'Garden': ['Plants', 'Pots', 'Garden Tools', 'Outdoor Furniture'],

        # Sports & Outdoors
        'Fitness': ['Weights', 'Yoga Mats', 'Resistance Bands', 'Cardio Equipment'],
        'Cycling': ['Bikes', 'Helmets', 'Accessories', 'Apparel'],
        'Camping': ['Tents', 'Sleeping Bags', 'Backpacks', 'Cooking Gear'],
        'Winter Sports': ['Skis', 'Snowboards', 'Boots', 'Apparel'],
        'Water Sports': ['Surfboards', 'Kayaks', 'Life Vests', 'Wetsuits'],

        # Books & Media
        'Books': ['Fiction', 'Non-Fiction', 'Comics', 'Magazines'],
        'E-Books': ['Fiction eBooks', 'Non-Fiction eBooks', 'Audiobooks'],
        'Music': ['CDs', 'Vinyl', 'Digital Albums'],
        'Movies': ['DVDs', 'Blu-rays', 'Digital Movies'],
        'Games': ['Video Games', 'PC Games', 'Game Codes'],

        # Health & Beauty
        'Skincare': ['Moisturizers', 'Cleansers', 'Serums', 'Sunscreen'],
        'Makeup': ['Lipstick', 'Foundation', 'Eyeshadow', 'Mascara'],
        'Fragrances': ['Perfumes', 'Colognes', 'Body Sprays'],
        'Hair Care': ['Shampoo', 'Conditioner', 'Styling Products', 'Hair Tools'],
        'Supplements': ['Vitamins', 'Protein', 'Minerals', 'Herbal'],

        # Toys & Games
        'Board Games': ['Strategy Games', 'Party Games', 'Family Games', 'Card Games'],
        'Action Figures': ['Superheroes', 'Movie Characters', 'Anime Figures'],
        'Puzzles': ['Jigsaw Puzzles', '3D Puzzles', 'Brain Teasers'],
        'Building Sets': ['LEGO', 'Building Blocks', 'Construction Toys'],
        'Dolls': ['Fashion Dolls', 'Baby Dolls', 'Collectible Dolls']
    }
}

# ============================================================================
# BRANDS (by category)
# ============================================================================

BRANDS = {
    'Electronics': ['TechPro', 'ElectroMax', 'DigitalEdge', 'SmartTech', 'InnovateTech', 'GadgetHub'],
    'Clothing': ['FashionFirst', 'StyleCo', 'UrbanWear', 'ChicBoutique', 'TrendSetter', 'ModernFit'],
    'Home & Garden': ['HomeStyle', 'GardenPro', 'LivingSpace', 'DecorMaster', 'CozyHome'],
    'Sports & Outdoors': ['ActiveLife', 'SportsPro', 'FitGear', 'OutdoorX', 'AdventureGear'],
    'Books & Media': ['ReadMore', 'MediaHub', 'BookWorld', 'ContentPlus'],
    'Health & Beauty': ['BeautyFirst', 'WellnessPro', 'GlowCo', 'HealthPlus', 'NaturalCare'],
    'Toys & Games': ['PlayTime', 'FunZone', 'ToyWorld', 'GameMaster', 'KidsJoy']
}

# ============================================================================
# COLORS
# ============================================================================

COLORS = [
    'Black', 'White', 'Gray', 'Silver',
    'Red', 'Blue', 'Green', 'Yellow',
    'Orange', 'Purple', 'Pink', 'Brown',
    'Beige', 'Navy', 'Gold', 'Rose Gold'
]

# ============================================================================
# ORDER ATTRIBUTES
# ============================================================================

PAYMENT_METHODS = ['credit_card', 'paypal', 'invoice', 'sofort', 'apple_pay', 'google_pay']
PAYMENT_METHOD_WEIGHTS = [0.45, 0.25, 0.15, 0.08, 0.04, 0.03]

SHIPPING_METHODS = ['standard', 'express', 'overnight', 'pickup']
SHIPPING_METHOD_WEIGHTS = [0.70, 0.20, 0.05, 0.05]

SHIPPING_DESCRIPTIONS = {
    'standard': 'Standard Shipping (3-5 business days)',
    'express': 'Express Shipping (1-2 business days)',
    'overnight': 'Overnight Shipping (next business day)',
    'pickup': 'In-Store Pickup'
}

ORDER_SYS_CDS = ['ECM', 'ERP', 'Mobile App']
ORDER_SYS_CD_WEIGHTS = [0.80, 0.15, 0.05]

DATA_SOURCE_SYSTEMS = ['magento', 'erp', 'shopify', 'custom']
DATA_SOURCE_WEIGHTS = [0.50, 0.30, 0.15, 0.05]

STORES = ['online', 'store_zurich', 'store_bern', 'store_basel', 'store_geneva']
STORE_WEIGHTS = [0.85, 0.06, 0.04, 0.03, 0.02]

LANGUAGES = ['en', 'de', 'fr', 'it']
LANGUAGE_WEIGHTS = [0.50, 0.30, 0.15, 0.05]

CURRENCY_CODES = ['CHF', 'EUR', 'USD']
CURRENCY_WEIGHTS = [0.70, 0.20, 0.10]

CANCEL_REASONS = ['CUSTOMER', 'INVENTORY', 'PAYMENT', 'FRAUD', 'OTHER']
CANCEL_REASON_WEIGHTS = [0.50, 0.25, 0.15, 0.05, 0.05]

# ============================================================================
# PRICING & MARGINS
# ============================================================================

# Product pricing ranges
PRICE_RANGES = {
    'Electronics': (50.0, 2000.0),
    'Clothing': (15.0, 200.0),
    'Home & Garden': (10.0, 500.0),
    'Sports & Outdoors': (20.0, 300.0),
    'Books & Media': (5.0, 50.0),
    'Health & Beauty': (8.0, 150.0),
    'Toys & Games': (5.0, 100.0)
}

# Discount percentage when product is on sale
DISCOUNT_PCT_MIN = 0.05
DISCOUNT_PCT_MAX = 0.30

# Margin rates (as fraction of revenue)
MARGIN_RATE_MIN = 0.30
MARGIN_RATE_MAX = 0.50

# Shipping costs
SHIPPING_COST_MIN = 5.0
SHIPPING_COST_MAX = 15.0
SHIPPING_MARGIN_MIN = 2.0
SHIPPING_MARGIN_MAX = 5.0

# Voucher amounts
VOUCHER_AMOUNT_MIN = 5.0
VOUCHER_AMOUNT_MAX = 25.0

# TAX rate (Swiss VAT)
TAX_RATE = 0.077  # 7.7%

# ============================================================================
# CUSTOMER DEMOGRAPHICS
# ============================================================================

COUNTRIES = ['US', 'CH', 'DE', 'GB']
COUNTRY_WEIGHTS = [0.30, 0.40, 0.20, 0.10]

GENDERS = ['M', 'F', 'O']
GENDER_WEIGHTS = [0.48, 0.48, 0.04]

# Age distribution (in years)
AGE_MIN = 18
AGE_MAX = 80

# ============================================================================
# STOCK DISTRIBUTION
# ============================================================================

STOCK_DISTRIBUTION = [
    (0, 50, 0.10),      # Low stock: 10%
    (50, 200, 0.50),    # Medium stock: 50%
    (200, 500, 0.30),   # High stock: 30%
    (500, 1000, 0.10)   # Very high stock: 10%
]

# ============================================================================
# ORDER QUANTITY DISTRIBUTION
# ============================================================================

# Quantity per product in order
QUANTITY_MIN = 1
QUANTITY_MAX = 5
QUANTITY_WEIGHTS = [0.60, 0.25, 0.10, 0.03, 0.02]  # Heavily weighted toward 1-2 items

# Number of products per order (Poisson λ=2.5 results in this distribution)
AVG_PRODUCTS_PER_ORDER = 2.5

# ============================================================================
# RETURN TIMING
# ============================================================================

# Days after order when return happens
RETURN_DELAY_MIN = 7
RETURN_DELAY_MAX = 60

# ============================================================================
# UNIQUE ID FORMATS
# ============================================================================

SKU_PREFIX = "SKU"
PRODUCT_ID_PREFIX = "PROD"
GROUP_ID_PREFIX = "GROUP"
ORDER_ID_PREFIX = "ORD"
CUSTOMER_PREFIX = "CUST"
PERSONA_PREFIX = "PERS"
VOUCHER_PREFIX = "VOUCH"
FEE_PREFIX = "FEE"

CATEGORY_TOP_PREFIX = "CAT-TOP"
CATEGORY_MED_PREFIX = "CAT-MED"
CATEGORY_SUB_PREFIX = "CAT-SUB"

# ============================================================================
# PRODUCT PROPERTIES (for product_property_optimized table)
# ============================================================================

# Size options by category
SIZE_OPTIONS = {
    'Electronics': ['Standard', 'Compact', 'Large', 'XL'],
    'Clothing': ['XS', 'S', 'M', 'L', 'XL', 'XXL', '3XL'],
    'Home & Garden': ['Small', 'Medium', 'Large', 'XL'],
    'Sports & Outdoors': ['S', 'M', 'L', 'XL', 'One Size'],
    'Books & Media': ['Standard', 'Large Print', 'Pocket'],
    'Health & Beauty': ['Travel Size', 'Standard', 'Family Size'],
    'Toys & Games': ['Small', 'Medium', 'Large']
}

# Shoe sizes (for Clothing category items that are shoes/boots)
SHOE_SIZES = ['36', '37', '38', '39', '40', '41', '42', '43', '44', '45']

# Material options by category
MATERIAL_OPTIONS = {
    'Electronics': ['Aluminum', 'Plastic', 'Glass', 'Carbon Fiber', 'Stainless Steel', 'Titanium'],
    'Clothing': ['Cotton', 'Polyester', 'Wool', 'Silk', 'Linen', 'Denim', 'Leather', 'Synthetic'],
    'Home & Garden': ['Wood', 'Metal', 'Ceramic', 'Plastic', 'Stone', 'Glass', 'Bamboo'],
    'Sports & Outdoors': ['Synthetic', 'Mesh', 'Rubber', 'Nylon', 'Polyester', 'Neoprene'],
    'Books & Media': ['Paper', 'Cardboard', 'Plastic', 'Digital'],
    'Health & Beauty': ['Plastic', 'Glass', 'Aluminum', 'Natural', 'Organic'],
    'Toys & Games': ['Plastic', 'Wood', 'Metal', 'Fabric', 'Cardboard']
}

# Weight ranges by category (in grams)
WEIGHT_RANGES = {
    'Electronics': [(100, 500), (500, 2000), (2000, 5000)],
    'Clothing': [(100, 300), (300, 600), (600, 1200)],
    'Home & Garden': [(200, 1000), (1000, 5000), (5000, 15000)],
    'Sports & Outdoors': [(200, 800), (800, 3000), (3000, 10000)],
    'Books & Media': [(100, 400), (400, 800), (800, 1500)],
    'Health & Beauty': [(50, 200), (200, 500), (500, 1000)],
    'Toys & Games': [(100, 500), (500, 2000), (2000, 5000)]
}

# Client ID and source system for properties
PROPERTY_CLIENT_ID = "demo-client-001"
PROPERTY_SRC_SYS_ID = "mock-system"

# ============================================================================
# REVIEW CONFIGURATION
# ============================================================================

REVIEW_PREFIX = "REV"
NUM_REVIEWS = 3000

# Rating distribution (1-5 stars)
RATING_VALUES = [1, 2, 3, 4, 5]
RATING_WEIGHTS = [0.05, 0.10, 0.20, 0.30, 0.35]  # Skewed toward 4-5

# High returners get ratings shifted down by 1
RATING_VALUES_HIGH_RETURNER = [1, 2, 3, 4, 5]
RATING_WEIGHTS_HIGH_RETURNER = [0.15, 0.25, 0.30, 0.20, 0.10]

VERIFIED_PURCHASE_PCT = 0.80  # 80% verified purchases
REVIEW_DELAY_MIN = 7          # Days after purchase
REVIEW_DELAY_MAX = 90         # Days after purchase

# Review title templates by rating
REVIEW_TITLES_POSITIVE = [
    "Great product!", "Excellent quality", "Highly recommended",
    "Very satisfied", "Love it!", "Perfect", "Exactly what I needed",
    "Outstanding", "Best purchase", "Five stars"
]
REVIEW_TITLES_NEUTRAL = [
    "Decent product", "It's okay", "Average quality",
    "Does the job", "Nothing special", "Fair enough",
    "As expected", "Acceptable"
]
REVIEW_TITLES_NEGATIVE = [
    "Disappointed", "Not worth the price", "Poor quality",
    "Would not recommend", "Returned it", "Below expectations",
    "Waste of money", "Very poor"
]

# ============================================================================
# INVENTORY CONFIGURATION
# ============================================================================

INVENTORY_SNAPSHOT_WEEKS = 51  # ~1 year of weekly snapshots
INVENTORY_SNAPSHOT_START = date(2025, 2, 17)  # First Monday
INVENTORY_SNAPSHOT_END = END_DATE

WAREHOUSES = ['WH-ZURICH', 'WH-BERN', 'WH-BASEL']
WAREHOUSE_WEIGHTS = [0.60, 0.25, 0.15]

WAREHOUSE_DETAILS = {
    'WH-ZURICH': {'name': 'Zurich Central Warehouse', 'zipcode': '8005'},
    'WH-BERN': {'name': 'Bern Distribution Center', 'zipcode': '3014'},
    'WH-BASEL': {'name': 'Basel Logistics Hub', 'zipcode': '4057'},
}

RESTOCK_THRESHOLD_PCT = 0.20  # Restock when stock drops below 20% of initial
RESTOCK_MULTIPLIER_MIN = 0.5  # Restock 50-150% of initial stock
RESTOCK_MULTIPLIER_MAX = 1.5
OUT_OF_STOCK_TARGET_PCT = 0.05  # ~5% of snapshots should be OOS

# ============================================================================
# SUPPLIER CONFIGURATION
# ============================================================================

SUPPLIER_PREFIX = "SUP"
PURCHASE_ORDER_PREFIX = "PO"
NUM_SUPPLIERS = 25

SUPPLIER_COUNTRIES = ['CH', 'DE', 'CN', 'IT', 'SE', 'US']
SUPPLIER_COUNTRY_WEIGHTS = [0.30, 0.25, 0.15, 0.10, 0.10, 0.10]

SUPPLIER_PAYMENT_TERMS = ['NET30', 'NET45', 'NET60', 'NET90']
SUPPLIER_PAYMENT_TERMS_WEIGHTS = [0.35, 0.30, 0.25, 0.10]

SUPPLIER_CURRENCIES = {'CH': 'CHF', 'DE': 'EUR', 'CN': 'USD', 'IT': 'EUR', 'SE': 'EUR', 'US': 'USD'}

SUPPLIER_ACTIVE_PCT = 0.85

# Lead time ranges by country (days)
SUPPLIER_LEAD_TIMES = {
    'CH': (5, 10),
    'DE': (7, 14),
    'CN': (25, 45),
    'IT': (10, 18),
    'SE': (8, 15),
    'US': (15, 30),
}

SUPPLIER_MIN_ORDER_VALUES = {
    'CH': (100, 500),
    'DE': (200, 800),
    'CN': (1000, 5000),
    'IT': (150, 600),
    'SE': (200, 700),
    'US': (500, 2000),
}

# Category-to-supplier mapping
SUPPLIER_NAMES_BY_CATEGORY = {
    'Electronics': ['TechSource GmbH', 'Dragon Electronics Ltd', 'SmartParts AG', 'CircuitFlow Inc'],
    'Clothing': ['Alpine Textiles AG', 'Milano Fashion SRL', 'Nordic Fabrics AB'],
    'Home & Garden': ['HomeGoods Europe GmbH', 'Nordic Home AB', 'GardenCraft CH'],
    'Sports & Outdoors': ['SportSupply AG', 'ActiveGear GmbH'],
    'Books & Media': ['MediaDistro GmbH', 'BookSource Ltd'],
    'Health & Beauty': ['NaturaCare SRL', 'BioSupply AG', 'WellnessSource GmbH'],
    'Toys & Games': ['PlayFactory GmbH', 'ToyWorld Ltd'],
}

# Supplier city mapping
SUPPLIER_CITIES = {
    'CH': [('Zurich', '8001'), ('Basel', '4001'), ('Bern', '3011'), ('Lausanne', '1003')],
    'DE': [('Munich', '80331'), ('Hamburg', '20095'), ('Berlin', '10115'), ('Frankfurt', '60311')],
    'CN': [('Shenzhen', '518000'), ('Shanghai', '200000'), ('Guangzhou', '510000')],
    'IT': [('Milan', '20121'), ('Rome', '00184'), ('Florence', '50122')],
    'SE': [('Stockholm', '11120'), ('Gothenburg', '41101')],
    'US': [('New York', '10001'), ('Los Angeles', '90001'), ('Chicago', '60601')],
}

# Purchase order configuration
NUM_PURCHASE_ORDERS = 2000
AVG_ITEMS_PER_PO = 3
SUPPLIER_COST_RATIO_MIN = 0.30  # Unit cost = 30-60% of retail price
SUPPLIER_COST_RATIO_MAX = 0.60

PO_STATUS_VALUES = ['delivered', 'partially_delivered', 'in_transit', 'confirmed', 'pending', 'cancelled']
PO_STATUS_WEIGHTS = [0.70, 0.10, 0.08, 0.05, 0.04, 0.03]

PO_QUALITY_VALUES = ['accepted', 'pending', 'partial_reject', 'rejected']
PO_QUALITY_WEIGHTS = [0.85, 0.08, 0.05, 0.02]

PO_LATE_DELIVERY_PCT = 0.20  # 20% of deliveries are late

# ============================================================================
# SHIPPING / SHIPMENT CONFIGURATION
# ============================================================================

SHIPMENT_PREFIX = "SHP"
SHIPMENT_EVENT_PREFIX = "EVT"

# Carriers and their weights
CARRIERS = ['Swiss Post', 'DHL', 'DPD', 'UPS', 'FedEx']
CARRIER_WEIGHTS = [0.35, 0.25, 0.20, 0.12, 0.08]

# Carrier specialties (used for method-carrier affinity)
CARRIER_METHOD_AFFINITY = {
    'standard': ['Swiss Post', 'DPD', 'DHL'],
    'express': ['DHL', 'UPS', 'FedEx'],
    'overnight': ['FedEx', 'UPS'],
    'pickup': [],  # No carrier for pickup
}

# Carrier cost as fraction of shipping_cost (what we pay vs what customer pays)
CARRIER_COST_RATIO = {
    'Swiss Post': (0.55, 0.70),
    'DHL': (0.60, 0.80),
    'DPD': (0.50, 0.65),
    'UPS': (0.70, 0.90),
    'FedEx': (0.75, 0.95),
}

# Shipment flow probabilities
SHIPMENT_NORMAL_PCT = 0.87        # Normal delivery
SHIPMENT_FAILED_FIRST_PCT = 0.10  # Failed first attempt, delivered on retry
SHIPMENT_RETURNED_PCT = 0.03      # Returned to sender

# Multiple shipments per order probability
MULTI_SHIPMENT_PCT = 0.12  # 12% of orders have 2+ shipments

# Event flows (ordered list of event_types per scenario)
SHIPMENT_FLOW_NORMAL = [
    'created', 'picking', 'picked', 'packed', 'label_printed',
    'handed_to_carrier', 'in_transit', 'at_sorting_hub',
    'out_for_delivery', 'delivered'
]
SHIPMENT_FLOW_EXPRESS = [
    'created', 'picked', 'packed', 'handed_to_carrier',
    'in_transit', 'delivered'
]
SHIPMENT_FLOW_FAILED_RETRY = [
    'created', 'picking', 'picked', 'packed', 'label_printed',
    'handed_to_carrier', 'in_transit', 'at_sorting_hub',
    'out_for_delivery', 'delivery_attempted',
    'out_for_delivery', 'delivered'
]
SHIPMENT_FLOW_RETURNED = [
    'created', 'picking', 'picked', 'packed', 'label_printed',
    'handed_to_carrier', 'in_transit', 'at_sorting_hub',
    'out_for_delivery', 'delivery_attempted',
    'delivery_attempted', 'failed_delivery',
    'return_initiated', 'returned_to_sender'
]

# Extra events inserted for certain conditions
SHIPMENT_EXTRA_HUB_CHANCE = 0.40       # 40% chance of extra at_sorting_hub event
SHIPMENT_CUSTOMS_COUNTRIES = ['US', 'CN', 'GB']  # Non-EU countries need customs

# Timing between events (hours)
SHIPMENT_EVENT_TIMING = {
    'created': (0, 0),                    # Start
    'picking': (1, 4),                    # 1-4 hours after created
    'picked': (0.25, 0.75),              # 15-45 min after picking
    'packed': (0.33, 1.0),              # 20-60 min after picked
    'label_printed': (0.08, 0.25),       # 5-15 min after packed
    'handed_to_carrier': (1, 6),         # 1-6 hours after label
    'in_transit': (2, 12),               # 2-12 hours after handoff
    'at_sorting_hub': (6, 48),           # 6-48 hours in transit (domestic)
    'at_sorting_hub_intl': (48, 168),    # 2-7 days for international
    'customs_clearance': (24, 72),       # 1-3 days
    'out_for_delivery': (4, 24),         # 4-24 hours after last hub
    'delivered': (2, 8),                 # 2-8 hours after out_for_delivery
    'delivery_attempted': (2, 6),        # 2-6 hours after out_for_delivery
    'failed_delivery': (0.5, 1),         # Shortly after last attempt
    'return_initiated': (24, 48),        # 1-2 days after failed
    'returned_to_sender': (48, 120),     # 2-5 days return trip
}

# Delivery attempt failure reasons
DELIVERY_FAILURE_NOTES = [
    'Customer not home',
    'Wrong address',
    'Access denied - no buzzer code',
    'Business closed',
    'Refused by recipient',
    'Package too large for mailbox',
    'Address not found',
    'Weather delay',
]

# Sorting hub locations
SORTING_HUBS = {
    'CH': ['Zurich Hub', 'Bern Hub', 'Basel Hub', 'Lausanne Hub'],
    'DE': ['Frankfurt Hub', 'Munich Hub', 'Hamburg Hub'],
    'intl': ['Leipzig Int. Hub', 'Zurich Airport Hub', 'Geneva Airport Hub'],
}
