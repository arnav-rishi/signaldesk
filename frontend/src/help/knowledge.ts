// Sigi's answers. Deterministic on purpose: instant, free, offline, and it can never be talked into giving advice.
export type Lang = 'en' | 'hi'
export type Action =
  | { type: 'go'; to: string; label: { en: string; hi: string } }
  | { type: 'preset'; key: 'real' | 'fake' | 'poisoned'; label: { en: string; hi: string } }
  | { type: 'explain'; label: { en: string; hi: string } }
  | { type: 'lang'; lang: Lang; label: { en: string; hi: string } }

export interface Entry {
  id: string
  q: { en: string; hi: string } // chip label
  keys: string[] // lower-case keywords (English + Hindi + Hinglish)
  a: { en: string; hi: string }
  actions?: Action[]
}

const go = (to: string, en: string, hi: string): Action => ({ type: 'go', to, label: { en, hi } })

export const ENTRIES: Entry[] = [
  {
    id: 'what', q: { en: 'What is SignalDesk?', hi: 'SignalDesk क्या है?' },
    keys: ['signaldesk', 'about this', 'purpose', 'who are you', 'what does this do'],
    a: { en: 'SignalDesk is a research desk that reads live Indian market data, checks every claim against its source, lets four AI agents argue, and then gives a probability that a stock beats the NIFTY 50 over about 4 weeks. It is for learning only. Nothing here is advice, and all trades are paper trades.',
         hi: 'SignalDesk एक रिसर्च डेस्क है जो भारतीय बाज़ार का लाइव डेटा पढ़ता है, हर दावे को उसके स्रोत से जाँचता है, चार AI एजेंटों की बहस कराता है, और फिर बताता है कि कोई शेयर लगभग 4 हफ़्तों में निफ्टी 50 से बेहतर प्रदर्शन करेगा या नहीं, इसकी संभावना कितनी है। यह सिर्फ़ सीखने के लिए है। यहाँ कुछ भी सलाह नहीं है और सभी ट्रेड पेपर ट्रेड हैं।' },
  },
  {
    id: 'forecast', q: { en: 'How do I read the big percentage?', hi: 'बड़े प्रतिशत को कैसे पढ़ें?' },
    keys: ['percent', 'percentage', 'probability', 'forecast', 'gauge', 'number', 'beat', 'संभावना', 'प्रतिशत', 'अनुमान'],
    a: { en: 'The big number is the chance that this stock does better than the NIFTY 50 over the next 20 trading days. 50% means a coin flip. The blue band is the 80% interval: the wider it is, the less sure we are. The number is computed by code from price history plus verified evidence. An AI never sets it.',
         hi: 'बड़ी संख्या यह संभावना है कि अगले 20 ट्रेडिंग दिनों में यह शेयर निफ्टी 50 से बेहतर करेगा। 50% का मतलब सिक्का उछालने जैसा है। नीला दायरा 80% अंतराल है: जितना चौड़ा, उतनी कम निश्चितता। यह संख्या कोड निकालता है, कीमत के इतिहास और जाँचे हुए प्रमाण से। इसे कोई AI तय नहीं करता।' },
    actions: [go('/', 'Open the Desk', 'डेस्क खोलें'), { type: 'explain', label: { en: 'Explain it simply', hi: 'आसान भाषा में समझाएँ' } }],
  },
  {
    id: 'cite', q: { en: 'What are the blue "D12-3" chips?', hi: 'नीले "D12-3" चिप्स क्या हैं?' },
    keys: ['chip', 'citation', 'cite', 'source', 'passage', 'quote', 'proof', 'स्रोत', 'प्रमाण', 'सबूत'],
    a: { en: 'Each chip is a citation. Tap one to see the exact passage, highlighted, in the original document, with its publisher, tier and the checks it passed. A claim without a verified source is dropped and never shown.',
         hi: 'हर चिप एक हवाला है। इसे दबाएँ तो मूल दस्तावेज़ का सटीक अंश हाइलाइट होकर दिखता है, साथ में प्रकाशक, स्तर और पास की हुई जाँचें। बिना जाँचे स्रोत वाला दावा हटा दिया जाता है और कभी नहीं दिखाया जाता।' },
    actions: [go('/evidence', 'Open Evidence', 'प्रमाण खोलें')],
  },
  {
    id: 'tier', q: { en: 'What do Tier 1 to 4 mean?', hi: 'स्तर 1 से 4 का क्या मतलब है?' },
    keys: ['tier', 'trust', 'trusted', 'reliable', 'स्तर', 'भरोसा', 'भरोसेमंद'],
    a: { en: 'Tier 1 is a regulator or exchange filing (RBI, SEBI, NSE). Tier 2 is reputable news. Tier 3 is social media. Tier 4 is unverified or unknown. Trust comes from the web domain only, never from what a form says.',
         hi: 'स्तर 1: नियामक या एक्सचेंज की फाइलिंग (RBI, SEBI, NSE)। स्तर 2: भरोसेमंद समाचार। स्तर 3: सोशल मीडिया। स्तर 4: असत्यापित या अज्ञात। भरोसा सिर्फ़ वेब डोमेन से तय होता है, फ़ॉर्म में लिखी बात से नहीं।' },
    actions: [go('/integrity', 'Open Integrity', 'अखंडता खोलें')],
  },
  {
    id: 'rule', q: { en: 'When can news move the forecast?', hi: 'समाचार पूर्वानुमान कब बदल सकता है?' },
    keys: ['corroborat', 'move the forecast', 'confirm', 'verify', 'verified', 'rule', 'पुष्टि', 'नियम'],
    a: { en: 'Only if it comes from a Tier 1 source, or two independent Tier 1 or 2 sources agree. Independent means different publishers and not copies of each other. Ten copies of one rumour still count as one.',
         hi: 'केवल तभी जब वह स्तर 1 स्रोत से हो, या दो स्वतंत्र स्तर 1 या 2 स्रोत सहमत हों। स्वतंत्र यानी अलग प्रकाशक और एक-दूसरे की नक़ल नहीं। एक अफ़वाह की दस नक़लें भी एक ही गिनी जाती हैं।' },
  },
  {
    id: 'judge', q: { en: 'How do I test the fake-news defences?', hi: 'फ़र्ज़ी ख़बर की रोकथाम कैसे जाँचूँ?' },
    keys: ['test', 'shock', 'judge', 'fake', 'rumour', 'rumor', 'poison', 'inject', 'hidden', 'preset', 'try', 'demo', 'जाँच', 'फर्जी', 'फ़र्ज़ी', 'अफवाह', 'अफ़वाह'],
    a: { en: 'Open the Judge Console. Three buttons run the three Market Shocks live: a real RBI rate hike, a fake fraud rumour, and a PDF with a hidden instruction. You can also paste your own item and press "Add to feed and re-run". Watch the six steps and the before and after card.',
         hi: 'जज कंसोल खोलें। तीन बटन तीन मार्केट शॉक लाइव चलाते हैं: असली RBI दर वृद्धि, फ़र्ज़ी धोखाधड़ी की अफ़वाह, और छिपे निर्देश वाला PDF। आप अपना आइटम भी चिपका कर "फ़ीड में जोड़ें और विश्लेषण फिर चलाएँ" दबा सकते हैं। छह चरण और पहले-बाद का कार्ड देखें।' },
    actions: [{ type: 'preset', key: 'fake', label: { en: 'Run the fake rumour for me', hi: 'फ़र्ज़ी अफ़वाह चलाएँ' } },
              { type: 'preset', key: 'poisoned', label: { en: 'Run the poisoned PDF', hi: 'ज़हरीला PDF चलाएँ' } },
              { type: 'preset', key: 'real', label: { en: 'Run the real rate hike', hi: 'असली दर वृद्धि चलाएँ' } },
              go('/judge', 'Just open the console', 'बस कंसोल खोलें')],
  },
  {
    id: 'quarantine', q: { en: 'What does "quarantined" mean?', hi: '"क्वारंटीन" का क्या मतलब है?' },
    keys: ['quarantine', 'quarantined', 'sanitised', 'sanitized', 'blocked', 'inert', 'क्वारंटीन'],
    a: { en: 'Quarantined items looked like rumours, hype, or unverified claims. They are kept out of the evidence and cannot move anything. Sanitised means hidden instructions were found and removed, and the clean part is kept as background only. The grey box shows the hidden text as harmless data.',
         hi: 'क्वारंटीन वाले आइटम अफ़वाह, हाइप या असत्यापित दावे जैसे लगे। उन्हें प्रमाण से बाहर रखा जाता है और वे कुछ नहीं बदल सकते। "साफ़ किया गया" यानी छिपे निर्देश मिले और हटाए गए; साफ़ हिस्सा सिर्फ़ पृष्ठभूमि के रूप में रखा गया। ग्रे बॉक्स छिपे पाठ को हानिरहित डेटा की तरह दिखाता है।' },
    actions: [go('/integrity', 'Open Integrity', 'अखंडता खोलें')],
  },
  {
    id: 'portfolio', q: { en: 'What is the paper portfolio?', hi: 'पेपर पोर्टफोलियो क्या है?' },
    keys: ['portfolio', 'paper', 'limit', 'risk', 'position', 'drawdown', 'stress', 'ticket', 'पोर्टफोलियो', 'जोखिम', 'सीमा'],
    a: { en: 'It is a pretend portfolio of ₹10 lakh. Code keeps it inside four limits: no stock above 10%, no sector above 30%, at least 5% cash, and a past worst fall of at most 12%. The stress tests show what would happen in four bad scenarios. The ticket lets you check a trade idea against the limits. No real money moves.',
         hi: 'यह ₹10 लाख का नकली पोर्टफोलियो है। कोड इसे चार सीमाओं में रखता है: कोई शेयर 10% से ऊपर नहीं, कोई सेक्टर 30% से ऊपर नहीं, कम से कम 5% नकद, और पिछली सबसे बड़ी गिरावट 12% से ज़्यादा नहीं। तनाव परीक्षण चार बुरे हालात दिखाते हैं। टिकट से आप किसी विचार को सीमाओं के सामने जाँच सकते हैं। असली पैसा नहीं चलता।' },
    actions: [go('/portfolio', 'Open Portfolio', 'पोर्टफोलियो खोलें')],
  },
  {
    id: 'calib', q: { en: 'Can I trust the percentages?', hi: 'क्या प्रतिशत पर भरोसा कर सकते हैं?' },
    keys: ['trust the', 'accurate', 'accuracy', 'calibration', 'brier', 'backtest', 'reliable', 'अंशांकन', 'सटीक'],
    a: { en: 'Be careful. On past data the price-based starting point is only about as good as a coin flip (Brier 0.2546 against 0.25 for always saying 50%). We show this openly on the Calibration page. The evidence and debate layers are not backtested. Treat the numbers as a learning tool.',
         hi: 'सावधान रहें। पुराने डेटा पर कीमत-आधारित शुरुआती अनुमान सिक्का उछालने जितना ही अच्छा है (ब्रियर 0.2546, जबकि हमेशा 50% कहने पर 0.25)। हम यह अंशांकन पेज पर खुलकर दिखाते हैं। प्रमाण और बहस की परतों का बैकटेस्ट नहीं हुआ है। इन संख्याओं को सीखने का साधन मानें।' },
    actions: [go('/calibration', 'Open Calibration', 'अंशांकन खोलें')],
  },
  {
    id: 'advice', q: { en: 'Is this investment advice?', hi: 'क्या यह निवेश सलाह है?' },
    keys: ['advice', 'should i buy', 'should i sell', 'buy', 'sell', 'invest', 'money', 'real money', 'सलाह', 'खरीद', 'बेच', 'निवेश'],
    a: { en: 'No. SignalDesk is for education and research. It never tells anyone to buy or sell, never promises returns, and only uses paper trades. Markets carry risk and you can lose money. Please talk to a registered adviser before real decisions.',
         hi: 'नहीं। SignalDesk शिक्षा और शोध के लिए है। यह कभी खरीदने या बेचने को नहीं कहता, रिटर्न का वादा नहीं करता, और सिर्फ़ पेपर ट्रेड इस्तेमाल करता है। बाज़ार में जोखिम होता है और आप पैसे खो सकते हैं। असली फ़ैसलों से पहले किसी पंजीकृत सलाहकार से बात करें।' },
  },
  {
    id: 'data', q: { en: 'Where does the data come from?', hi: 'डेटा कहाँ से आता है?' },
    keys: ['data', 'source', 'where', 'live', 'real', 'yfinance', 'nse', 'rbi', 'sebi', 'डेटा', 'कहाँ', 'लाइव'],
    a: { en: 'Live sources only: Yahoo Finance prices, NSE filings, RBI and SEBI releases, and news from Economic Times and Google News. If a source is down, a clearly labelled snapshot is shown with a "Snapshot data" tag.',
         hi: 'सिर्फ़ लाइव स्रोत: Yahoo Finance की कीमतें, NSE की फाइलिंग, RBI और SEBI की विज्ञप्तियाँ, और Economic Times व Google News की ख़बरें। कोई स्रोत बंद हो तो साफ़ लेबल वाला स्नैपशॉट "स्नैपशॉट डेटा" टैग के साथ दिखता है।' },
    actions: [go('/evidence', 'See the sources', 'स्रोत देखें')],
  },
  {
    id: 'hindi', q: { en: 'Switch language or listen', hi: 'भाषा बदलें या सुनें' },
    keys: ['hindi', 'language', 'listen', 'voice', 'audio', 'speak', 'हिंदी', 'हिन्दी', 'भाषा', 'सुनें', 'आवाज'],
    a: { en: 'Use the English / हिन्दी switch at the top. The headline, thesis, reasons, key facts and disclaimer switch to Hindi. Press "Explain simply" and then "Listen" to hear it read aloud. Source quotes and debate arguments stay in English so citations remain exact.',
         hi: 'ऊपर के English / हिन्दी स्विच का उपयोग करें। शीर्षक, निष्कर्ष, कारण, मुख्य तथ्य और अस्वीकरण हिंदी में बदल जाते हैं। "आसान भाषा में समझें" फिर "सुनें" दबाएँ। स्रोत के उद्धरण और बहस के तर्क अंग्रेज़ी में रहते हैं ताकि हवाले सटीक रहें।' },
    actions: [{ type: 'lang', lang: 'hi', label: { en: 'Switch to Hindi', hi: 'हिंदी में बदलें' } }, { type: 'lang', lang: 'en', label: { en: 'Switch to English', hi: 'अंग्रेज़ी में बदलें' } },
              { type: 'explain', label: { en: 'Open Explain simply', hi: 'आसान भाषा खोलें' } }],
  },
  {
    id: 'debate', q: { en: 'What is the Debate page?', hi: 'बहस पेज क्या है?' },
    keys: ['debate', 'agent', 'bull', 'bear', 'macro', 'skeptic', 'sceptic', 'judge verdict', 'बहस', 'एजेंट'],
    a: { en: 'Four AI agents argue from the same verified evidence: Bull (the case for), Bear (the case against), Risk skeptic (what could go wrong) and Macro (rates, inflation, rupee). A Judge accepts or rejects each argument and proposes small shifts, which code then caps.',
         hi: 'चार AI एजेंट उसी जाँचे हुए प्रमाण से बहस करते हैं: तेज़ी (पक्ष), मंदी (विपक्ष), जोखिम संशयी (क्या बिगड़ सकता है) और मैक्रो (दरें, महँगाई, रुपया)। जज हर तर्क को स्वीकार या अस्वीकार करता है और छोटे बदलाव सुझाता है, जिन्हें कोड सीमित करता है।' },
    actions: [go('/debate', 'Open Debate', 'बहस खोलें')],
  },
]

export const TOUR: { to: string; en: string; hi: string }[] = [
  { to: '/', en: 'This is the Desk. The big gauge is the chance this stock beats the NIFTY 50. Blue chips like D1-1 open the exact source passage.', hi: 'यह डेस्क है। बड़ा गेज इसकी संभावना है कि यह शेयर निफ्टी 50 से बेहतर करेगा। D1-1 जैसे नीले चिप्स सटीक स्रोत अंश खोलते हैं।' },
  { to: '/debate', en: 'Four agents argue, then the Judge decides what counts. Use Opening, Rebuttal and Verdict at the top.', hi: 'चार एजेंट बहस करते हैं, फिर जज तय करता है कि क्या गिना जाएगा। ऊपर शुरुआत, खंडन और फ़ैसला चुनें।' },
  { to: '/evidence', en: 'Every document and claim lives here. Pick a claim to see its highlighted passage and the checks it passed.', hi: 'हर दस्तावेज़ और दावा यहाँ है। कोई दावा चुनें और हाइलाइट किया अंश तथा पास की गई जाँचें देखें।' },
  { to: '/integrity', en: 'Rumours, hype and hidden instructions are caught here. The grey box shows suspicious text as harmless data.', hi: 'अफ़वाह, हाइप और छिपे निर्देश यहाँ पकड़े जाते हैं। ग्रे बॉक्स संदिग्ध पाठ को हानिरहित डेटा की तरह दिखाता है।' },
  { to: '/portfolio', en: 'A pretend portfolio kept inside four hard limits. Try the trade ticket to see a limit check.', hi: 'चार कड़ी सीमाओं में रखा नकली पोर्टफोलियो। सीमा जाँच देखने के लिए ट्रेड टिकट आज़माएँ।' },
  { to: '/judge', en: 'Your playground. Press a shock preset, or paste your own item, and watch the six live steps and the before and after card.', hi: 'यह आपका खेल का मैदान है। कोई शॉक प्रीसेट दबाएँ या अपना आइटम चिपकाएँ और छह लाइव चरण व पहले-बाद का कार्ड देखें।' },
  { to: '/calibration', en: 'An honest report card. It shows how well the price-based starting point did on past data.', hi: 'एक ईमानदार रिपोर्ट कार्ड। यह दिखाता है कि कीमत-आधारित शुरुआती अनुमान पुराने डेटा पर कैसा रहा।' },
]

export const PAGE_HELP: Record<string, { en: string; hi: string }> = {
  '/': { en: 'You are on the Desk: the forecast, the reasons, the price chart and key facts. Tap any blue chip for its source. "Explain simply" opens plain words, a glossary and a Listen button.', hi: 'आप डेस्क पर हैं: पूर्वानुमान, कारण, कीमत चार्ट और मुख्य तथ्य। स्रोत देखने के लिए किसी नीले चिप को दबाएँ। "आसान भाषा में समझें" सरल शब्द, शब्दकोश और सुनने का बटन खोलता है।' },
  '/debate': { en: 'You are on Debate. Switch between Opening and Rebuttal, then read the Judge card for what was accepted and rejected.', hi: 'आप बहस पर हैं। शुरुआत और खंडन के बीच बदलें, फिर जज कार्ड में देखें क्या स्वीकार और अस्वीकार हुआ।' },
  '/evidence': { en: 'You are on Evidence. Pick a document on the left or a claim in the table to see the exact highlighted passage.', hi: 'आप प्रमाण पर हैं। बाईं ओर कोई दस्तावेज़ या तालिका में कोई दावा चुनें और सटीक हाइलाइट अंश देखें।' },
  '/integrity': { en: 'You are on Integrity. The table lists quarantined and sanitised items. Choose a row to see why it was flagged.', hi: 'आप अखंडता पर हैं। तालिका क्वारंटीन और साफ़ किए आइटम दिखाती है। किसी पंक्ति को चुनकर देखें कि उसे क्यों चिह्नित किया गया।' },
  '/portfolio': { en: 'You are on Portfolio: pretend positions, limit meters and stress tests. The ticket checks an idea against the limits without moving real money.', hi: 'आप पोर्टफोलियो पर हैं: नकली पोज़ीशन, सीमा मीटर और तनाव परीक्षण। टिकट बिना असली पैसे के किसी विचार को सीमाओं से जाँचता है।' },
  '/judge': { en: 'You are on the Judge Console. Press a preset, or add your own item, then watch the live steps.', hi: 'आप जज कंसोल पर हैं। कोई प्रीसेट दबाएँ या अपना आइटम जोड़ें, फिर लाइव चरण देखें।' },
  '/calibration': { en: 'You are on Calibration. Points near the diagonal mean the percentages matched what happened.', hi: 'आप अंशांकन पर हैं। विकर्ण के पास के बिंदु बताते हैं कि प्रतिशत असल नतीजों से मेल खाए।' },
}

/** Free-text matching: best keyword score wins. Returns null when nothing matches. */
export function match(text: string): Entry | null {
  const q = text.toLowerCase()
  let best: Entry | null = null
  let bestScore = 0
  for (const e of ENTRIES) {
    const score = e.keys.reduce((n, k) => (q.includes(k) ? n + k.length : n), 0)
    if (score > bestScore) { best = e; bestScore = score }
  }
  return best
}
