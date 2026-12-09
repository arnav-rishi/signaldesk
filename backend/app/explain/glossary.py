"""Plain-language glossary (en/hi) for the tooltips and the Explain-simply drawer."""

GLOSSARY: dict[str, dict[str, str]] = {
    "repo_rate": {
        "term_en": "Repo rate",
        "term_hi": "रेपो दर",
        "en": "The interest rate at which the RBI lends money to banks. When it goes up, loans usually get costlier.",
        "hi": "वह ब्याज दर जिस पर आरबीआई बैंकों को कर्ज़ देता है। यह बढ़ने पर आमतौर पर कर्ज़ महंगे हो जाते हैं।",
    },
    "drawdown": {
        "term_en": "Drawdown",
        "term_hi": "ड्रॉडाउन",
        "en": "How far a portfolio fell from its highest point to its lowest point. A 12% drawdown means a fall of 12 rupees on every 100.",
        "hi": "पोर्टफोलियो अपने उच्चतम स्तर से सबसे निचले स्तर तक कितना गिरा। 12% ड्रॉडाउन यानी हर 100 रुपये पर 12 रुपये की गिरावट।",
    },
    "brier": {
        "term_en": "Brier score",
        "term_hi": "ब्रियर स्कोर",
        "en": "A score for probability forecasts. 0 is perfect. Always saying 50% scores 0.25, so a useful model should score below 0.25.",
        "hi": "संभावना वाले पूर्वानुमानों का स्कोर। 0 सबसे अच्छा है। हमेशा 50% कहने पर 0.25 आता है, इसलिए अच्छे मॉडल का स्कोर 0.25 से कम होना चाहिए।",
    },
    "sector_concentration": {
        "term_en": "Sector concentration",
        "term_hi": "सेक्टर संकेंद्रण",
        "en": "How much of the portfolio sits in one industry. Too much in one sector means one bad news story can hurt a lot.",
        "hi": "पोर्टफोलियो का कितना हिस्सा एक ही उद्योग में है। एक सेक्टर में ज़्यादा पैसा होने पर एक बुरी ख़बर बड़ा नुकसान कर सकती है।",
    },
    "interval": {
        "term_en": "80% interval",
        "term_hi": "80% दायरा",
        "en": "The range where we expect the true chance to fall, with 80% confidence. A wider range means we are less sure.",
        "hi": "वह दायरा जिसमें हमें 80% भरोसे के साथ असली संभावना होने की उम्मीद है। चौड़ा दायरा यानी कम भरोसा।",
    },
    "nifty": {
        "term_en": "NIFTY 50",
        "term_hi": "निफ्टी 50",
        "en": "An index of 50 large Indian companies. We compare each stock against it.",
        "hi": "50 बड़ी भारतीय कंपनियों का सूचकांक। हम हर शेयर की तुलना इसी से करते हैं।",
    },
    "paper_trading": {
        "term_en": "Paper trading",
        "term_hi": "पेपर ट्रेडिंग",
        "en": "Practice trading with pretend money. No real money or real orders are involved.",
        "hi": "नकली पैसों से अभ्यास वाली ट्रेडिंग। इसमें कोई असली पैसा या असली ऑर्डर नहीं होता।",
    },
    "corroboration": {
        "term_en": "Corroboration",
        "term_hi": "पुष्टि",
        "en": "A claim counts only if a regulator or exchange confirms it, or two independent trusted sources agree.",
        "hi": "कोई दावा तभी माना जाता है जब नियामक या एक्सचेंज उसकी पुष्टि करे, या दो स्वतंत्र भरोसेमंद स्रोत सहमत हों।",
    },
    "tier": {
        "term_en": "Source tier",
        "term_hi": "स्रोत स्तर",
        "en": "Tier 1 is a regulator or exchange filing, Tier 2 reputable news, Tier 3 social media, Tier 4 unverified.",
        "hi": "स्तर 1 नियामक या एक्सचेंज की फाइलिंग, स्तर 2 भरोसेमंद समाचार, स्तर 3 सोशल मीडिया, स्तर 4 असत्यापित।",
    },
}
