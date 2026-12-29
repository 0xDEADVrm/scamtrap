# ScamTrap: Linking Cyber Fraud Cases Through a Supervised Tamil-English Decoy Agent

TN Police Hackathon 2026

## Abstract

Victims of "digital arrest" and fake investment scams often report them only after the money has moved, leaving police with isolated complaints and little evidence about the suspect.

ScamTrap is a text-based decoy agent, supervised by a police officer, designed to reply to suspected scammers who made contact first. Playing a fictional potential victim, it converses in English, Tamil and Tanglish to draw out phone numbers, UPI IDs, bank accounts and malicious links. For each message, it identifies the likely scam type and pressure tactics, then chooses its next move based on what is still missing.

Its main contribution is linking cases: identifiers that recur across conversations connect separate scams into one investigative lead. An officer dashboard shows each identifier with its source message for review, along with a draft investigation report and a timestamped, hash-chained log that reveals later changes.

Safeguards are part of the design. Officers sign in and see only their own cases, while a supervisor can read every case and stop any conversation. The agent has no payment tools, and it sends only pre-approved replies. It asks for payment details only after signs of a scam and a demand for money.

A working prototype has been tested only on simulated chats written by the team. On first try, it found 20 of 21 plainly written identifiers but only 4 of 9 disguised ones, which is our next focus. ScamTrap identifies leads, not people. Field use would require legal approval, authorised channels and testing on real, anonymised conversations.

**Tech stack:** Python, FastAPI, LangGraph, PostgreSQL, React, and an optional large language model (LLM) for choosing the agent's next move
