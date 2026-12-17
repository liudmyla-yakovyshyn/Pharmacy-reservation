# Lab 3 — Behavior

## Sequence diagram: UC2 Do Something Else

<!-- Replace the title with the number and the name of YOUR main use case — the one you specified in Lab 1. -->

```mermaid
sequenceDiagram
    actor User as Role One
    participant Web as Web App
    participant API
    participant DB as Database

    User->>Web: do something
    Web->>API: POST /things
    API->>DB: read what the rule needs
    DB-->>API: rows
    alt the rule says no
        API-->>Web: 409 Conflict, with the reason
        Web-->>User: shows the reason
    else it is allowed
        API->>DB: insert the thing
        DB-->>API: saved
        API-->>Web: 201 Created, with the thing
        Web-->>User: shows the result
    end
```

How it follows the use case:

| Use case | In the diagram |
|---|---|
| steps _TODO_ | _TODO: which messages_ |
| extension _TODO_ | _TODO: which branch of `alt`_ |

## State machine: SecondClass

<!-- Replace SecondClass with the name of YOUR entity with a life cycle. -->

```mermaid
stateDiagram-v2
    direction LR
    [*] --> StateOne : create
    StateOne --> StateTwo : eventOne [guard] / effect
    StateOne --> StateFour : eventTwo
    StateTwo --> StateThree : eventThree
    StateThree --> [*]
    StateFour --> [*]
```

The states are the values of the enumeration in the [class diagram](../2-structure/README.md).

## State-event table

Every state meets every event. A cell says what happens: **→ State** (a transition), **reject** (the user gets an
error, nothing changes), **ignore** (nothing changes, no error) or **n/a** (the event cannot occur in this state).
No cell stays empty.

| State \ Event | eventOne | eventTwo | eventThree |
|---|---|---|---|
| **StateOne** | → StateTwo, if the guard holds; else reject | → StateFour | _TODO_ |
| **StateTwo** | _TODO_ | _TODO_ | → StateThree |
| **StateThree** | _TODO_ | _TODO_ | _TODO_ |
| **StateFour** | _TODO_ | _TODO_ | _TODO_ |

## Findings

| # | Cell | What the table showed | Decision |
|---|---|---|---|
| **F1** | _TODO: State × event_ | _TODO: what you had not thought about_ | _TODO: what you decided, and what you changed in the diagram_ |

## Tests that follow from the model (optional now — you automate at least one in Lab 5)

| Test | Events | Expected | Covers |
|---|---|---|---|
| TC1 | _TODO_ | _TODO_ | the main path |
| TC2 | _TODO_ | _TODO_ | a "reject" cell |
