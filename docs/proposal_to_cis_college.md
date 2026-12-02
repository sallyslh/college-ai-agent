# Proposal: An AI Admissions & Course Advisor for CIS College

**Prepared by:** Blnk Creative Studio
**Date:** August 28, 2026
**Subject:** Adopting an AI-powered messaging and admissions assistant to handle CIS College's inquiry volume across all branches

---

## 1. Executive Summary

CIS College receives a high volume of student inquiries every day — about courses, pricing, eligibility, and enrollment — spread across many branches and channels. Much of this volume is repetitive: the same handful of questions, asked hundreds of times, by different students, at different branches, at all hours.

This proposal presents an AI agent purpose-built for CIS College that answers these inquiries instantly and consistently, around the clock, while escalating to a human staff member the moment a conversation genuinely needs one (a discount request, a complex edge case, a frustrated student). It is not a generic chatbot layered on top of PDFs — it has been built directly from CIS College's real course catalog, real pricing logic, real admissions rules, and real sales funnel, and has already been tested end-to-end.

The goal of this proposal is to walk through the problem as it currently affects CIS College, the solution as it has been built, and why it is ready to be adopted rather than merely proposed on paper.

---

## 2. The Problem

### 2.1 Slow response times are costing enrollments

A prospective student who messages CIS College and does not get a fast, confident answer is a student who is one message away from asking a competing institution the same question. In vocational and professional training, where many students are comparing several colleges at once, response speed is often the deciding factor — not just price or reputation.

### 2.2 Staff time is consumed by repetitive questions

The large majority of inbound messages are not unique — they are variations of "How much is this course?", "Do I qualify?", "What are the hours?", "Where is the nearest branch?". Every one of these currently requires a staff member's attention, taking time away from the conversations that actually need a human: negotiating a discount, resolving a complaint, closing a hesitant lead.

### 2.3 No consistent coverage outside business hours

Inquiries do not stop when the branches close. Messages sent in the evening or on weekends sit unanswered until the next business day, by which point some students have already moved on.

### 2.4 Inconsistent answers across branches

With CIS College operating across many branches, different staff members can give slightly different answers to the same question — different pricing, different eligibility criteria, different course descriptions. This inconsistency erodes trust and creates avoidable confusion and complaints.

---

## 3. The Proposed Solution

An AI agent that acts as a knowledgeable admissions advisor and sales representative — not a scripted FAQ bot. It:

- **Answers directly.** If a student asks "how much is X," it answers immediately with the real price. It never forces a student through a questionnaire before answering a direct question.
- **Qualifies only when useful.** If a student asks "which course is right for me," it asks one relevant question at a time, using information the student has already given rather than re-asking it.
- **Knows the real catalog.** It draws on CIS College's actual courses, categories, branch locations, prerequisites, and eligibility rules — not generic or invented information.
- **Understands meaning, not just keywords.** A student asking about "aesthetic related courses" is correctly matched to Skin Care, Women Hairdressing, Nail Care, and Photography — courses whose names don't contain the word "aesthetic" at all — because the system searches by meaning.
- **Enforces real business rules automatically.** Discounts are capped at CIS College's actual policy (25% without approval), and anything beyond that is routed to a human rather than decided by the AI.
- **Knows when to hand off.** The moment a conversation needs a human — a discount negotiation, a complaint, a student who is clearly frustrated — the system escalates to staff, who can take over the conversation directly through an admin panel built for exactly this purpose.
- **Works around the clock, at every branch, at the same time**, giving every student the same accurate, consistent answer regardless of when or where they ask.

---

## 4. Feature Highlights

Every one of these is a real, distinct capability — not a single generic chatbot skill. They are worth calling out individually because each one solves a specific way CIS College currently loses time or loses students.

- **Instant, direct answers.** A direct question ("how much is X," "what are the hours," "where's the nearest branch") gets a direct, immediate answer — never a questionnaire gate before the student gets what they asked for.

- **"Not sure what course is right for you?" — guided recommendation for lost students.** Not every student arrives knowing what they want. For exactly this case, the system has a quiz-based recommendation flow: it asks a few targeted questions about the student's goals, interests, and background, and points them to specific matching courses. This turns an undecided, "just looking" visitor — the kind of lead that normally goes cold — into someone with a concrete next step, without ever making them sit through a form before getting value.

- **Meaning-based course search.** The system understands intent, not just keywords. A student asking about "aesthetic related courses" is correctly matched to Skin Care, Women Hairdressing, Nail Care, and Photography — none of which have "aesthetic" in the name — because matching is done by meaning, not text search.

- **Policy-enforced pricing and discounts.** Every price and every discount follows CIS College's actual, current policy (including the 25%-without-approval cap) automatically and identically at every branch — nothing is left to improvisation.

- **Live human takeover, on demand.** The moment a conversation needs a person — a discount negotiation, a complaint, a hesitant student — staff can see the live conversation and take it over directly through an admin panel built specifically for this handoff.

- **One consistent system, every branch, all the time.** All 30 branches give the same accurate answer, at any hour, which today is something even a fully staffed branch network cannot guarantee.

- **Student accounts with application tracking.** Students can log in, see the status of their application, and pick up a conversation where they left off — already built and working.

- **Roadmap: online-course progress tracking and automatic next-course suggestions.** This is where the platform can grow next, and it is worth pointing out now because the foundation for it already exists. The same student-account layer that tracks applications today is built to extend directly into online course delivery: as CIS College brings courses online, the system can track exactly where each student is in a course — modules completed, progress percentage, time spent — and automatically suggest the right next course based on that real progress. That turns the platform from a one-time admissions assistant into an ongoing learning companion that keeps re-engaging a student after enrollment, instead of going quiet the moment they sign up.

---

## 5. Why This Is Ready, Not a Concept

The single biggest risk in any proposal like this is usually: "this sounds good, but does it actually work with our real data?" For CIS College, that question has already been answered, because the system has been built directly from the college's own materials rather than from assumptions:

- **A real, live database** of 90 verified courses (with real hours, pricing logic, delivery mode, and certificates), 30 real branch locations grouped by region, and real prerequisite and eligibility rules — all sourced from CIS College's own documents, not estimated.
- **A real knowledge base** of 571 content chunks drawn from actual course outlines and sales scripts, cleaned and verified, including courses that only existed in Arabic-language source material, which were translated rather than dropped so no course was lost.
- **The real sales funnel**, extracted from CIS College's actual Sales Funnel Plan — Lead Generation, Lead Qualification, Proposal, Enrollment, Retention — with the college's real KPIs and discount strategy, not a generic funnel invented for the demo.
- **The real admissions application**, built field-for-field from CIS College's physical Admission Application form.
- **Tested, not just built.** Real test queries have been run against the live system and logged, including edge cases discovered and fixed through manual testing.
- **A full working product**, not a prototype: a chat interface, course browsing and comparison, a quiz-based course recommendation flow, an online registration form, student accounts, and an admin panel that lets staff monitor and take over conversations in real time.

In short: this is not a proposal to build something and hope it fits CIS College later. It already fits, because it was built from CIS College's own data from the start.

---

## 6. Addressing the Obvious Concerns

**"What if it gives a wrong answer?"**
It only answers from CIS College's verified data — courses that couldn't be verified against a real source document were deliberately excluded rather than guessed at. Anything sensitive (discounts above policy, complaints, ambiguous situations) is routed to a human, not resolved by the AI.

**"What if a student wants to talk to a real person?"**
They can, at any point. The admin panel lets staff see live conversations and take over instantly.

**"Will it replace staff?"**
No — it removes the repetitive first-line volume so staff time goes toward the conversations that actually need a human judgment call: negotiating, reassuring, closing.

**"Does it only work for one branch?"**
It already covers all 30 branches with consistent, identical answers, which today is something even human staff cannot guarantee.

---

## 7. Suggested Path Forward

1. **Review the current system** against real CIS College questions, side by side with how those same questions are answered today.
2. **Run it alongside existing channels** on a limited scope first (a subset of branches or courses), so results can be compared directly before any wider rollout.
3. **Expand coverage** once the college is satisfied with accuracy and tone, to the full course catalog and all branches.
4. **Layer in reporting**, so the college gets visibility into inquiry volume, common questions, and conversion — data that does not exist today because these conversations currently leave no record.

---

## 8. Closing

CIS College already has the volume, the branch network, and the demand that make this kind of system valuable — the messages are coming in regardless. The only question is whether they are answered instantly, consistently, and around the clock, or whether they continue to depend on however many staff happen to be available at that branch, at that hour, that day.

This system exists, works with CIS College's real courses and real rules today, and is ready to be seen in action.
