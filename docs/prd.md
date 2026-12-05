# PRD: MFS-Next: Future of Mobile Transactons (Prototype)

## 1. Overview
- Problem: Mobile money apps make people tap through many screens for simple tasks. This prototype shows a future where a customer just says what they want in a chat, and the app understands and does it safely.
- Target user: Mobile money customers; demo audience (stakeholders) watching the prototype
- Platform: web, android, ios (phone app: Android first, iPhone supported from the same app; the web prototype stays as it is)
- Pitch: Say "send 50tk to Rafiq" and it is done, with the same safety checks as today.
- Demo only: no real money moves. All accounts, balances, and transactions are pretend.
- Technical direction stated by the user is kept verbatim in `prompt_log/2026_12_01.txt` for the architect. Technical direction for the phone app is kept verbatim in `prompt_log/2026_12_05.txt`.

## 2. Goals and non-goals
- Goals: Understand plain-language requests for 4 actions; guide each action through a clear, safe step-by-step flow; show money really moving between demo accounts
- Non-goals: Real payments; real sign-up or identity checks; actions other than the 4 listed

## 3. Roles
- Customer: a demo account holder who chats to check balance, send money, cash out, or recharge a phone
- Agent: one of 3 demo cash-out points that receives cash-out money

## 4. User stories
- R-01 Demo accounts with starting money and history [MVP] [MUST] [APPROVED]
- R-02 Choose which demo customer I am [MVP] [MUST] [APPROVED]
- R-03 Understand my request and start the right action [MVP] [MUST] [APPROVED]
- R-04 Ask only for the details still missing [MVP] [MUST] [APPROVED]
- R-05 Confirm with PIN and see the transaction processed [MVP] [MUST] [APPROVED]
- R-06 Send money [MVP] [MUST] [APPROVED]
- R-07 Cash out [MVP] [MUST] [APPROVED]
- R-08 Mobile recharge [MVP] [MUST] [APPROVED]
- R-09 View balance and recent transactions [MVP] [MUST] [APPROVED]
- R-10 Auto-approve direct commands [MVP] [MUST] [APPROVED]
- R-11 Use the prototype as a phone app [MVP] [MUST] [APPROVED]
- Note: R-11 is an approved exception to the 10-story MVP limit. It adds a platform for R-01 to R-10, not a new business feature.

## 5. Key journeys
- J-01 Guided send money: R-01 -> R-02 -> R-03 -> R-04 -> R-05 -> R-06
- J-02 One-line send money with auto-approve: R-10 -> R-03 -> R-05 -> R-06
- J-03 Cash out: R-03 -> R-04 -> R-05 -> R-07
- J-04 Recharge a phone: R-03 -> R-04 -> R-05 -> R-08
- J-05 See money arrive: R-06 -> R-02 (switch to the receiver) -> R-09
- J-06 Guided send money on the phone: R-11 -> R-02 -> R-03 -> R-04 -> R-05 -> R-06 -> R-09 (receiver checked on the web)

## 6. Out of scope
- Real payments, banks, or mobile operators
- Real sign-up, identity checks, or PIN reset
- Add money, pay bill, merchant payment, savings, loans
- Voice input
- Languages other than English (Bangla or Banglish requests)
- Phone-only features: fingerprint or face unlock, notifications, picking receivers from the phone's contacts, offline use
- Publishing the phone app in the Play Store or App Store (the demo app is installed directly on demo phones)
- Tablet-specific layouts

## 7. Open questions
- None
