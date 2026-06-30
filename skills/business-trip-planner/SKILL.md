---
name: business-trip-planner
description: choose outbound and return flights for a travel request based on cities, travel dates, and preferred departure time windows.
---

# Flight Selector Skill

This skill is only about flight selection.

## Workflow

1. Identify the route:
   - departure city
   - destination city
   - outbound date
   - return date

2. Identify user preference:
   - outbound time preference
   - return time preference

3. Call the flight search tool:
   - search outbound flights
   - search return flights

4. Produce a concise result:
   - trip summary
   - outbound flight
   - return flight
   - notes and assumptions

## Rules

- Do not invent flight numbers.
- If the API does not return a usable flight, write `未获取到`.
- Prefer passenger flights over cargo flights.
