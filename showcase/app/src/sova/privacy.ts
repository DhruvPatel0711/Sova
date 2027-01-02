// What the privacy page says. Every line is checked against the code: docs/superpowers/specs/2026-12-31-own-keys-plan.md, section 4. A line for something new goes in together with it.
// A new kind of data that leaves this PC also needs a higher PAGE in sova/config.py, so that SOVA asks again.
export type Line = { what: string; more: string; strong?: boolean }
export type Part = { title: string; short: string; lines: Line[] }
export const PRIVACY: Part[] = [
  { title: "What leaves this PC", short: "Only for what you set to online, and only to the company you choose.", lines: [
    { what: "Your request and your answers to SOVA", more: "Also words you want typed into an app or a form, the names of your allowed folders and apps, today's date, and whether a web page is open." },
    { what: "Your voice, if speech is online", more: "Up to 30 seconds each time you hold the shortcut. A password you say goes with it: SOVA cannot find it in a recording.", strong: true },
    { what: "What SOVA reads aloud, if spoken replies are online", more: "This can hold file names, values from your documents and answers about a picture." },
    { what: "The picture or screen you ask about, if pictures are online", more: "With your question, the text SOVA read from it, and everything that can be seen on it, also passwords and private messages. SOVA cannot remove them.", strong: true },
    { what: "The text of an app's window, if working in apps is online", more: "For each step: the names of its buttons and boxes and what is written there, also the text of an open document, a table and the names of files. SOVA sends nothing from a window where it finds a box for a password, a code or a card number, but it can miss private things.", strong: true },
    { what: "Web searches and pages", more: "A search goes to Bing, and a page you ask for to its own site, through SOVA's Edge window." },
  ] },
  { title: "What stays here", short: "Your files, your history and your keys.", lines: [
    { what: "Files and the text in them", more: "Except a picture you ask about, a value SOVA reads aloud, and a document that is open in an app SOVA works in, while those are online." },
    { what: "Typed or spoken words in which SOVA finds a password, a code or a card number", more: "They are not sent as text. SOVA can miss one that nothing points to." },
    { what: "Pasted text", more: "It goes out only if you press “Yes, do this”, or while Full control is on." },
    { what: "Your history, the log and your keys", more: "A key goes only to the company it belongs to. SOVA sends nothing to its maker." },
  ] },
  { title: "What SOVA keeps", short: "On this PC only. You can delete it.", lines: [
    { what: "Your history, and a log of each action", more: "Until you delete it under History. Requests with a password, and what is typed into apps, are not kept." },
    { what: "What undo needs", more: "The last 20 tasks." },
    { what: "The number of online calls", more: "Time, name of the key, model and size, no words. For 31 days, or until you delete it under Privacy. The last 24 hours stay, because the limits count them." },
    { what: "Sign-ins, cookies and visits of SOVA's browser window", more: "Until you delete them under Privacy." },
    { what: "Your settings", more: "Until you delete the folder .sova in your user folder." },
    { what: "Your keys", more: "In Windows Credential Manager, until you remove them. Removing SOVA asks if they should go too. Recordings and screenshots are never saved." },
  ] },
]
export const RULES = "Each company has its own rules for what it gets. On a free plan it may use it, as Google does. OpenRouter passes it on to the company that runs the model."
