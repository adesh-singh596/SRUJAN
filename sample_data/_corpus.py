"""
Sentence frames for the QuickBite demo data. Owner: Member D.   (used only by generate_data.py)

Each frame is (text, category, sentiment, language). Words in {braces} are filled with random slot values
(dish, restaurant, minutes, amount ...), so two rows from the same frame are still different sentences.
Languages: en, hi_en (Hindi in English letters), hi (Hindi, Devanagari), mr (Marathi, Devanagari or English letters).
The texts are written the way customers write: they do NOT repeat the taxonomy keywords on purpose.
"""

SLOTS = {
    "pay": ["UPI", "credit card", "debit card", "Paytm wallet", "net banking"],
    "amt": [149, 189, 229, 259, 299, 349, 399, 449, 499, 549, 649, 799],
    "dish": ["biryani", "paneer wrap", "masala dosa", "veg burger", "margherita pizza", "thali", "momos", "pav bhaji", "chicken roll", "pasta"],
    "rest": ["Spice Route", "Burger Hub", "Dosa Corner", "Tandoor Tales", "Pizza Palace", "Wok Express", "Biryani House", "Chaat Street"],
    "mins": [40, 45, 50, 60, 70, 75, 90, 100],
    "days": [3, 4, 5, 6, 7, 8, 10, 12, 14],
    "area": ["Baner", "Kothrud", "Wakad", "Hinjewadi", "Viman Nagar", "Hadapsar", "Aundh", "Kharadi"],
    "device": ["Android phone", "iPhone", "Redmi phone", "Samsung phone", "OnePlus phone"],
    "screen": ["checkout", "cart", "order tracking screen", "payment page", "menu page", "search"],
    "code": ["FEAST50", "WELCOME100", "WEEKEND20", "DIWALI30", "FREEDEL", "SAVE75"],
    "ver": ["5.1", "5.1.2", "5.1.3"],
}

FRAMES = {
    # ------------------------------------------------------------------ payments
    "payment_failure": [
        ("My {pay} payment of ₹{amt} failed but the money was still debited from my account", "bug", "negative", "en"),
        ("Tried paying with {pay}, the app threw an error and then charged me again on retry", "bug", "negative", "en"),
        ("The payment page keeps spinning when I choose {pay}, I gave up after {mins} seconds", "bug", "negative", "en"),
        ("{pay} got declined three times even though my balance is fine", "bug", "negative", "en"),
        ("I was charged twice for one {dish} order, please reverse the extra ₹{amt}", "complaint", "negative", "en"),
        ("Order for ₹{amt} shows as failed in the app but my bank says the amount was deducted", "bug", "negative", "en"),
        ("Why does the app ask me to enter my card details again on every single order?", "question", "neutral", "en"),
        ("Please send the payment confirmation message instantly, I never know if the {pay} payment went through", "suggestion", "neutral", "en"),
        ("Payment went through on the first try today, checkout was smooth, thanks", "praise", "positive", "en"),
        ("UPI se payment fail ho gaya lekin ₹{amt} account se kat gaye", "bug", "negative", "hi_en"),
        ("Card baar baar decline ho raha hai, bank bol raha hai usse koi problem nahi", "bug", "negative", "hi_en"),
        ("Payment ke time app atak jaata hai aur phir order bhi place nahi hota", "bug", "negative", "hi_en"),
        ("Wallet se paise kat gaye par order confirm hi nahi hua, kya karu?", "question", "negative", "hi_en"),
        ("पेमेंट फेल हो गया लेकिन पैसे कट गए", "bug", "negative", "hi"),
        ("पेमेंट फेल झालं पण खात्यातून पैसे कापले गेले", "bug", "negative", "mr"),
    ],
    # ------------------------------------------------------------------ delivery time
    "late_delivery": [
        ("My order from {rest} took {mins} minutes, the app had promised 30", "complaint", "negative", "en"),
        ("Delivered {mins} minutes late and the {dish} was already cold", "complaint", "negative", "en"),
        ("Every weekend the delivery time in {area} doubles, what is going on?", "question", "negative", "en"),
        ("The estimated time kept changing from 25 to {mins} minutes and nobody told me why", "complaint", "negative", "en"),
        ("Waited an hour and ten minutes for a simple {dish}, this is not acceptable", "complaint", "negative", "en"),
        ("During the festival rush my order reached me almost {mins} minutes after the promised time", "complaint", "negative", "en"),
        ("Rider location on the map was stuck for {mins} minutes, then the order arrived late", "bug", "negative", "en"),
        ("Please show a realistic delivery time during rush hour instead of a fake 20 minutes", "suggestion", "neutral", "en"),
        ("Order arrived ten minutes before the promised time, great job", "praise", "positive", "en"),
        ("Order {mins} minute late aaya, khana bhi thanda ho gaya tha", "complaint", "negative", "hi_en"),
        ("{area} mein delivery roz late ho rahi hai, kuch karo please", "complaint", "negative", "hi_en"),
        ("Bhookh lagi thi aur order ek ghanta der se pahuncha, bahut bura laga", "complaint", "negative", "hi_en"),
        ("मेरा ऑर्डर बहुत देर से आया", "complaint", "negative", "hi"),
        ("ऑर्डर यायला खूप उशीर झाला", "complaint", "negative", "mr"),
        ("Order yayla {mins} minute jast lagle, kahi sangitle nahi", "complaint", "negative", "mr"),
    ],
    # ------------------------------------------------------------------ app slow / crash
    "app_performance": [
        ("The app crashes every time I open the {screen} on my {device}", "bug", "negative", "en"),
        ("Since version {ver} the app freezes on the {screen}, I have to force close it", "bug", "negative", "en"),
        ("App is very slow after the latest update, even the menu takes {mins} seconds to open", "bug", "negative", "en"),
        ("Keeps logging me out every time I switch to another app on my {device}", "bug", "negative", "en"),
        ("Search results take forever to load on mobile data", "bug", "negative", "en"),
        ("The {screen} shows a blank white screen for a few seconds and then the app shuts down", "bug", "negative", "en"),
        ("Did the update change something? Everything lags since yesterday on my {device}", "question", "negative", "en"),
        ("Please test the app on older phones too, it is unusable on my {device}", "suggestion", "negative", "en"),
        ("App feels much faster after the hotfix, thank you for fixing it", "praise", "positive", "en"),
        ("Update ke baad app baar baar band ho jaata hai, {screen} pe hi atak jaata hai", "bug", "negative", "hi_en"),
        ("App bahut hang karta hai, {device} pe toh chalta hi nahi", "bug", "negative", "hi_en"),
        ("Cart kholte hi app crash ho jaata hai, kab theek hoga?", "bug", "negative", "hi_en"),
        ("ऐप बार बार क्रैश हो रहा है", "bug", "negative", "hi"),
        ("अ‍ॅप सारखं हँग होतंय, अपडेटनंतर खूपच त्रास झाला", "bug", "negative", "mr"),
    ],
    # ------------------------------------------------------------------ refunds
    "refund_delay": [
        ("I cancelled my order {days} days ago and the refund of ₹{amt} has still not reached my account", "complaint", "negative", "en"),
        ("Still waiting for my money back after the {rest} order was cancelled, it has been {days} days", "complaint", "negative", "en"),
        ("The app says refund processed but my bank shows nothing after {days} days", "complaint", "negative", "en"),
        ("Support said the refund will take 2 days, now it is day {days}", "complaint", "negative", "en"),
        ("Refund came back as a wallet credit although I paid by {pay}, I wanted it in my bank", "complaint", "negative", "en"),
        ("How long does a refund take for a cancelled order, nobody gives a clear answer?", "question", "negative", "en"),
        ("Please show the refund status inside the app so we do not have to keep asking support", "suggestion", "neutral", "en"),
        ("Refund arrived within a day this time, much better than before", "praise", "positive", "en"),
        ("Order cancel kiya {days} din ho gaye, refund abhi tak nahi aaya", "complaint", "negative", "hi_en"),
        ("Paisa wapas kab milega? ₹{amt} ka refund pending hai", "question", "negative", "hi_en"),
        ("Refund ka message aaya par bank account mein kuch nahi dikha", "complaint", "negative", "hi_en"),
        ("रिफंड अभी तक नहीं आया", "complaint", "negative", "hi"),
        ("ऑर्डर कॅन्सल करून {days} दिवस झाले, रिफंड अजून आला नाही", "complaint", "negative", "mr"),
    ],
    # ------------------------------------------------------------------ coupons
    "coupon_offers": [
        ("Coupon {code} is not applying on orders above ₹{amt}", "bug", "negative", "en"),
        ("The banner says 50% off but the cart shows the full price", "complaint", "negative", "en"),
        ("Used a promo code and the discount vanished at the payment step", "bug", "negative", "en"),
        ("My cashback from last week never showed up, the offer said it would be instant", "complaint", "negative", "en"),
        ("Offer {code} says valid till Sunday but it expired on Friday", "complaint", "negative", "en"),
        ("Do the discounts work together with wallet balance?", "question", "neutral", "en"),
        ("Please add a clear list of active coupons so we do not have to guess the codes", "suggestion", "neutral", "en"),
        ("The festival offers were amazing, saved almost ₹{amt} this week", "praise", "positive", "en"),
        ("{code} coupon lagane par error aa raha hai, discount mil hi nahi raha", "bug", "negative", "hi_en"),
        ("Offer mein 50% off likha tha lekin cart mein poora paisa dikha raha hai", "complaint", "negative", "hi_en"),
        ("कूपन लगाने पर कोई डिस्काउंट नहीं मिला", "complaint", "negative", "hi"),
        ("कूपन लावला पण सवलत मिळाली नाही", "complaint", "negative", "mr"),
    ],
    # ------------------------------------------------------------------ food quality
    "food_quality": [
        ("The {dish} from {rest} arrived cold and the packing was leaking", "complaint", "negative", "en"),
        ("Found a hair in my {dish}, completely put me off", "complaint", "negative", "en"),
        ("{rest} {dish} was stale and had no taste, never ordering again", "complaint", "negative", "en"),
        ("Portion size of the {dish} has shrunk a lot compared to last month", "complaint", "negative", "en"),
        ("Half the {dish} had spilled into the bag, what a mess", "complaint", "negative", "en"),
        ("Is the food at {rest} fresh or reheated? Tastes the same every time", "question", "negative", "en"),
        ("Please ask restaurants to use sealed packing for hot food", "suggestion", "neutral", "en"),
        ("The {dish} was hot, fresh and tasted amazing, five stars", "praise", "positive", "en"),
        ("Khana bahut thanda tha aur {dish} mein koi swaad nahi tha", "complaint", "negative", "hi_en"),
        ("{rest} ka {dish} aaj bahut tasty tha, fresh aur garam", "praise", "positive", "hi_en"),
        ("Packing kharab thi, sab kuch bahar aa gaya tha", "complaint", "negative", "hi_en"),
        ("खाना बिल्कुल ठंडा और बासी था", "complaint", "negative", "hi"),
        ("जेवण थंड आले आणि चवही चांगली नव्हती", "complaint", "negative", "mr"),
    ],
    # ------------------------------------------------------------------ wrong / missing items
    "order_accuracy": [
        ("Ordered the {dish} without onion but got it with extra onion", "complaint", "negative", "en"),
        ("Two items were missing from my {rest} order, support asked me to send photos", "complaint", "negative", "en"),
        ("Received someone else's order, it was not even the same restaurant", "complaint", "negative", "en"),
        ("They sent the wrong size pizza and no dip sachets again", "complaint", "negative", "en"),
        ("My order came incomplete, the drinks were not in the bag", "complaint", "negative", "en"),
        ("Can restaurants please double check the bag before the rider leaves?", "suggestion", "neutral", "en"),
        ("Why does the app not let me report a missing item right after delivery?", "question", "negative", "en"),
        ("Everything was exactly as I ordered today, thank you", "praise", "positive", "en"),
        ("Galat order aa gaya, maine {dish} mangaya tha aur kuch aur mila", "complaint", "negative", "hi_en"),
        ("Order mein ek item missing tha, paisa poora liya fir bhi", "complaint", "negative", "hi_en"),
        ("मेरे ऑर्डर में एक आइटम कम था", "complaint", "negative", "hi"),
        ("चुकीची ऑर्डर आली, मी वेगळं मागवलं होतं", "complaint", "negative", "mr"),
    ],
    # ------------------------------------------------------------------ riders
    "delivery_partner": [
        ("The rider was rude and refused to come to the door in {area}", "complaint", "negative", "en"),
        ("Delivery partner called me three times and shouted when I did not pick up", "complaint", "negative", "en"),
        ("Rider left the bag at the gate without informing me", "complaint", "negative", "en"),
        ("Delivery person kept asking for a tip before handing over the order", "complaint", "negative", "en"),
        ("The rider could not find my building even after I shared the location", "complaint", "negative", "en"),
        ("Should I tip the delivery boy in cash or does the app handle it?", "question", "neutral", "en"),
        ("Please give riders a short training on how to talk to customers", "suggestion", "neutral", "en"),
        ("Very polite rider today, even waited in the rain, thank you", "praise", "positive", "en"),
        ("Delivery boy bahut rude tha, seedha baat hi nahi ki", "complaint", "negative", "hi_en"),
        ("Rider ne order gate pe hi chhod diya aur call bhi nahi uthaya", "complaint", "negative", "hi_en"),
        ("डिलीवरी वाले का व्यवहार बहुत खराब था", "complaint", "negative", "hi"),
        ("रायडर खूप उद्धटपणे बोलला", "complaint", "negative", "mr"),
    ],
    # ------------------------------------------------------------------ app features
    "app_features": [
        ("Please add a dark mode, the bright screen hurts my eyes at night", "feature_request", "neutral", "en"),
        ("Would love a one tap reorder button for my usual {dish}", "feature_request", "neutral", "en"),
        ("Can we have a veg only filter on the home screen?", "feature_request", "neutral", "en"),
        ("Please let us save more than one delivery address, I order for home and office", "feature_request", "neutral", "en"),
        ("The search filters reset every time I go back to the menu page", "bug", "negative", "en"),
        ("Home screen design is confusing, I cannot find my favourites", "complaint", "negative", "en"),
        ("Would be great if I could add delivery instructions for the rider", "feature_request", "neutral", "en"),
        ("Love the new home screen layout, so much easier to use", "praise", "positive", "en"),
        ("Dark mode chahiye please, raat mein aankhein dukhti hain", "feature_request", "neutral", "hi_en"),
        ("Favourites mein se reorder karne ka option hona chahiye", "feature_request", "neutral", "hi_en"),
        ("डार्क मोड चाहिए कृपया", "feature_request", "neutral", "hi"),
        ("अ‍ॅपमध्ये व्हेज फिल्टर हवा आहे", "feature_request", "neutral", "mr"),
    ],
    # ------------------------------------------------------------------ support
    "customer_support": [
        ("The support chatbot keeps repeating the same options and never connects me to a human agent", "complaint", "negative", "en"),
        ("Raised a ticket {days} days ago and nobody has replied", "complaint", "negative", "en"),
        ("Customer care call dropped twice and nobody called back", "complaint", "negative", "en"),
        ("Asked for a call back three times, still waiting", "complaint", "negative", "en"),
        ("I could not find the phone number for support anywhere in the app", "complaint", "negative", "en"),
        ("How do I reach a real person for an order issue?", "question", "neutral", "en"),
        ("Please add a help page that explains how refunds and cancellations work", "suggestion", "neutral", "en"),
        ("Support agent solved my problem in five minutes, excellent service", "praise", "positive", "en"),
        ("Customer care ne koi jawab nahi diya, ticket {days} din se open hai", "complaint", "negative", "hi_en"),
        ("Chatbot sirf same options dikhata hai, kisi insaan se baat karni hai", "complaint", "negative", "hi_en"),
        ("कस्टमर केयर से कोई जवाब नहीं मिला", "complaint", "negative", "hi"),
        ("सपोर्टकडून काहीच मदत मिळाली नाही", "complaint", "negative", "mr"),
    ],
    # ------------------------------------------------------------------ not about any theme
    "uncertain": [
        ("Good app overall, will keep ordering", "praise", "positive", "en"),
        ("Nice experience today", "praise", "positive", "en"),
        ("Do you deliver to {area}?", "question", "neutral", "en"),
        ("What are the working hours of {rest}?", "question", "neutral", "en"),
        ("Please add Jain food options", "feature_request", "neutral", "en"),
        ("Not bad but could be better", "complaint", "neutral", "en"),
        ("Loved the variety on offer this week", "praise", "positive", "en"),
        ("Thanks QuickBite", "praise", "positive", "en"),
        ("Is there a student membership plan?", "question", "neutral", "en"),
        ("Bahut accha laga, shukriya", "praise", "positive", "hi_en"),
        ("Aapka {area} wala outlet kab khulega?", "question", "neutral", "hi_en"),
        ("धन्यवाद, सब ठीक रहा", "praise", "positive", "hi"),
    ],
}

PRODUCT_AREA = {
    "payment_failure": "payments", "late_delivery": "delivery", "app_performance": "app", "refund_delay": "refunds",
    "coupon_offers": "offers", "food_quality": "restaurants", "order_accuracy": "orders",
    "delivery_partner": "delivery", "app_features": "app", "customer_support": "support", "uncertain": "",
}

# How an employee starts an informal note. {area} is filled in.
INFORMAL_OPENERS = [
    "Heard from a customer: ", "Outlet manager said: ", "Store visit note: ", "A regular in {area} told me: ",
    "Team lead at the hub said: ", "A colleague from the help desk says: ", "Customer told me at the Pune office: ",
    "Call centre colleague noted: ", "Overheard at the {area} outlet: ",
]
TAIL_EN = ["", "", "", "", " Please look into this.", " This is the third time this week.", " Happened again today.", " Very disappointed."]
TAIL_EN_POSITIVE = ["", "", "", " Keep it up!", " Thanks!"]
TAIL_HI = ["", "", "", " please dekho", " jaldi solve karo"]


# ---- extra frames: the small themes need more variety, so no sentence is reused too often ----
_EXTRA = {
    "delivery_partner": [
        ("The delivery partner cancelled after I waited {mins} minutes and then marked it as delivered", "complaint", "negative", "en"),
        ("Rider was on the phone the whole time and dropped the bag on the floor", "complaint", "negative", "en"),
        ("He did not follow the delivery instructions I added, rang the wrong bell twice", "complaint", "negative", "en"),
        ("The delivery boy asked me to come down to the main road to collect it", "complaint", "negative", "en"),
        ("Rider asked for extra money for the stairs, is that allowed?", "question", "negative", "en"),
        ("It would help if riders could see the gate number on the map", "suggestion", "neutral", "en"),
        ("Our regular rider in {area} is always polite and careful with the packing", "praise", "positive", "en"),
        ("Rider handled my {dish} very carefully, nothing spilled, good job", "praise", "positive", "en"),
        ("Rider ne bina bataye order kisi aur ko de diya, phone bhi band tha", "complaint", "negative", "hi_en"),
        ("Delivery wale bhaiya ne bahut accha behave kiya, thank you", "praise", "positive", "hi_en"),
        ("डिलीवरी बॉय ने फोन ही नहीं उठाया", "complaint", "negative", "hi"),
        ("रायडरने ऑर्डर दारात न देता बाहेरच ठेवली", "complaint", "negative", "mr"),
    ],
    "app_features": [
        ("Can you add a way to schedule an order for later in the day?", "feature_request", "neutral", "en"),
        ("Please show the calories for each dish, it would help a lot", "feature_request", "neutral", "en"),
        ("I wish I could split the bill with friends inside the app", "feature_request", "neutral", "en"),
        ("The order history does not let me filter by restaurant, please add that", "feature_request", "neutral", "en"),
        ("Why is there no option to change the app language to Marathi?", "question", "neutral", "en"),
        ("The menu photos are tiny, an option to zoom in would be useful", "suggestion", "neutral", "en"),
        ("The notification settings are hidden somewhere, I cannot turn off promotional alerts", "complaint", "negative", "en"),
        ("The new reorder section is really handy, saves me a lot of time", "praise", "positive", "en"),
        ("Order ko schedule karne ka option bhi chahiye, lunch ke liye pehle se book karna hai", "feature_request", "neutral", "hi_en"),
        ("App mein Hindi aur Marathi language ka option kab aayega?", "question", "neutral", "hi_en"),
        ("मेनूमध्ये कॅलरी दाखवायला हव्यात", "feature_request", "neutral", "mr"),
        ("ऐप में पसंदीदा रेस्टोरेंट की सूची चाहिए", "feature_request", "neutral", "hi"),
    ],
    "customer_support": [
        ("The agent kept asking for my order number even after I had shared it three times", "complaint", "negative", "en"),
        ("Chat support shuts at night, what do we do if the order is wrong at 11 pm?", "question", "negative", "en"),
        ("Support closed my ticket without solving anything", "complaint", "negative", "en"),
        ("I was transferred between three agents and had to explain the problem each time", "complaint", "negative", "en"),
        ("Please show an expected reply time when we raise a ticket", "suggestion", "neutral", "en"),
        ("The helpline keeps playing music for ten minutes and then disconnects", "complaint", "negative", "en"),
        ("The chat agent was very patient and sorted my problem quickly, well done", "praise", "positive", "en"),
        ("Got a call back within an hour, really appreciate the quick help", "praise", "positive", "en"),
        ("Support se baat ki par koi solution nahi mila, bas sorry bolte rahe", "complaint", "negative", "hi_en"),
        ("Ticket band kar diya bina bataye, ab dobara raise karna padega", "complaint", "negative", "hi_en"),
        ("सहायता केंद्रावर कोणीच फोन उचलला नाही", "complaint", "negative", "mr"),
        ("हेल्पलाइन पर घंटों इंतज़ार करना पड़ा", "complaint", "negative", "hi"),
    ],
    "order_accuracy": [
        ("I asked for no cheese on the {dish} and it came with extra cheese", "complaint", "negative", "en"),
        ("The sauce packets and cutlery were missing again from my {rest} order", "complaint", "negative", "en"),
        ("Got a regular coffee instead of the large one I paid for", "complaint", "negative", "en"),
        ("Half of my order was from a different restaurant", "complaint", "negative", "en"),
        ("The app showed my full order as delivered but one item never arrived", "complaint", "negative", "en"),
        ("Please add a checklist for restaurants so the packing mistakes reduce", "suggestion", "neutral", "en"),
        ("Is there a way to get the missing item without raising a full refund?", "question", "neutral", "en"),
        ("Packed exactly as I wanted, even the extra spice sachet was there", "praise", "positive", "en"),
        ("{dish} ki jagah kuch aur bhej diya, dobara order karna pada", "complaint", "negative", "hi_en"),
        ("Order mein cutlery aur sauce kuch nahi tha, phir se wahi galti", "complaint", "negative", "hi_en"),
        ("मागवलेल्या पदार्थाऐवजी दुसराच पदार्थ आला", "complaint", "negative", "mr"),
        ("ऑर्डर में चीज़ गलत मिली", "complaint", "negative", "hi"),
    ],
    "app_performance": [
        ("The app takes more than {mins} seconds just to show the home screen", "bug", "negative", "en"),
        ("Every time I add an item to the cart the app stutters and then hangs", "bug", "negative", "en"),
        ("Notifications arrive but when I tap them the app opens on a blank screen", "bug", "negative", "en"),
        ("My battery drains fast and the phone gets hot when QuickBite is open", "complaint", "negative", "en"),
        ("Loading spinner on the {screen} never ends, had to restart the app three times", "bug", "negative", "en"),
        ("Please fix the lag, I have been using the app for years and it was never this bad", "complaint", "negative", "en"),
        ("App ab smooth chal raha hai, thanks for the quick fix", "praise", "positive", "hi_en"),
        ("Menu load hone mein itna time lag raha hai ki order cancel kar diya", "complaint", "negative", "hi_en"),
    ],
    "coupon_offers": [
        ("The offer page showed a free dessert but it never got added to my cart", "complaint", "negative", "en"),
        ("Why is the delivery fee still charged when the coupon says free delivery?", "question", "negative", "en"),
        ("Referral bonus has not been credited even after my friend placed an order", "complaint", "negative", "en"),
        ("Coupon {code} works on one phone but not on the other with the same account", "bug", "negative", "en"),
        ("Please keep the festival discounts for a few more days, many people missed them", "suggestion", "neutral", "en"),
        ("Got a surprise discount on my birthday, really nice gesture", "praise", "positive", "en"),
        ("Cashback aaya hi nahi, offer mein toh instant likha tha", "complaint", "negative", "hi_en"),
        ("Free delivery wala offer lagane par bhi charge kat gaya", "complaint", "negative", "hi_en"),
        ("ऑफर कोड काम नहीं कर रहा", "bug", "negative", "hi"),
    ],
    "uncertain": [
        ("Can I change the phone number on my account?", "question", "neutral", "en"),
        ("Is there a gift card option for friends?", "question", "neutral", "en"),
        ("Please open an outlet near {area}", "feature_request", "neutral", "en"),
        ("Using the app since last year, it is okay", "complaint", "neutral", "en"),
        ("Any plans to start in other cities?", "question", "neutral", "en"),
        ("Happy with the service so far", "praise", "positive", "en"),
        ("Please add more healthy options to the menu", "suggestion", "neutral", "en"),
        ("What is the cancellation policy for scheduled orders?", "question", "neutral", "en"),
        ("Nothing special, just an average experience", "complaint", "neutral", "en"),
        ("Please add more sweets during festivals", "suggestion", "neutral", "en"),
        ("Mera account delete kaise karu?", "question", "neutral", "hi_en"),
        ("Sab theek hai, bas ek baar try kiya", "praise", "neutral", "hi_en"),
        ("शुक्रिया क्विकबाइट", "praise", "positive", "hi"),
        ("आभार, सेवा चांगली आहे", "praise", "positive", "mr"),
    ],
}
# Praise about the food is food_quality, not uncertain (codebook in docs/LABELING_GUIDE.md)
_EXTRA["food_quality"] = [("Great taste, the portion size was just right", "praise", "positive", "en")]
for _theme, _frames in _EXTRA.items():
    FRAMES[_theme].extend(_frames)


# ---- plain, everyday wording: most real customers just say "late", "crashes", "wrong item" ----
_PLAIN = {
    "late_delivery": [
        ("My order was very late today and nobody told me why", "complaint", "negative", "en"),
        ("Delivery got delayed by almost an hour again", "complaint", "negative", "en"),
        ("Why is my food always delayed on weekends?", "question", "negative", "en"),
        ("Third late delivery this month, I am thinking of switching apps", "complaint", "negative", "en"),
        ("Please give a proper delivery time instead of a fixed 30 minutes", "suggestion", "neutral", "en"),
        ("Delivery was on time today, well done", "praise", "positive", "en"),
        ("Delivery bahut late hui aaj, koi update bhi nahi aaya", "complaint", "negative", "hi_en"),
        ("Order delay ho gaya aur phir cancel bhi nahi ho raha tha", "complaint", "negative", "hi_en"),
    ],
    "app_performance": [
        ("The app keeps crashing when I try to place an order", "bug", "negative", "en"),
        ("App crashes as soon as I open it, had to reinstall", "bug", "negative", "en"),
        ("The app freezes at checkout every single time since the update", "bug", "negative", "en"),
        ("App hangs whenever I search for a restaurant", "bug", "negative", "en"),
        ("App is very slow today, even the cart takes ages", "bug", "negative", "en"),
        ("Since the last update the app crashes again and again", "bug", "negative", "en"),
        ("App is smooth again after the update, thank you", "praise", "positive", "en"),
        ("App baar baar crash ho raha hai, order hi nahi ho paa raha", "bug", "negative", "hi_en"),
    ],
    "order_accuracy": [
        ("Wrong order delivered today, this is the second time", "complaint", "negative", "en"),
        ("One item was missing from my order again", "complaint", "negative", "en"),
        ("Wrong item sent, I had to order again", "complaint", "negative", "en"),
        ("My order was incomplete, they forgot the {dish}", "complaint", "negative", "en"),
        ("Galat item aa gaya order mein, paisa waste", "complaint", "negative", "hi_en"),
    ],
    "app_features": [
        ("Please add a dark mode to the app", "feature_request", "neutral", "en"),
        ("The filters are too limited, I want a rating filter too", "feature_request", "neutral", "en"),
        ("Please improve the home screen design, it is too cluttered", "suggestion", "neutral", "en"),
        ("Reorder option is missing from my order history", "feature_request", "neutral", "en"),
    ],
    "delivery_partner": [
        ("The delivery boy was rude when I asked for the bill", "complaint", "negative", "en"),
        ("Rider was very polite and helpful today", "praise", "positive", "en"),
    ],
    "customer_support": [
        ("Customer care did not help at all, my ticket is still open", "complaint", "negative", "en"),
        ("The chat support was quick and the agent was very helpful", "praise", "positive", "en"),
    ],
}
for _theme, _frames in _PLAIN.items():
    FRAMES[_theme].extend(_frames)
