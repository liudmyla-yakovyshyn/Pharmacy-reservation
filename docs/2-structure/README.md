# Lab 2 — Structure and data

## Class diagram (domain model)

```mermaid
classDiagram
    direction LR
    class FirstClass {
        attributeOne
        attributeTwo
    }
    class SecondClass {
        attributeOne
        status : SecondClassStatus
    }
    class SecondClassStatus {
        <<enumeration>>
        StateOne
        StateTwo
        StateThree
        StateFour
    }
    FirstClass "1" -- "0..*" SecondClass : verb
    SecondClass ..> SecondClassStatus
```

How to read it:

- _TODO: one sentence for every association, in both directions. For example: "A Supervisor offers any number of
  Topics; a topic has exactly one supervisor."_

A rule that the diagram cannot show: _TODO (if you have one)_

## ERD

```mermaid
erDiagram
    first_classes ||--o{ second_classes : verb
    first_classes {
        integer id PK
        text attribute_one
        text attribute_two
    }
    second_classes {
        integer id PK
        integer first_class_id FK
        text attribute_one
        text status
    }
```

## From the class diagram to the ERD

| In the class diagram | In the ERD | Rule used |
|---|---|---|
| class `FirstClass` | table `first_classes` | a class becomes a table; its name is plural and lower-case |
| `FirstClass "1" -- "0..*" SecondClass` | `second_classes.first_class_id` FK | one-to-many: the foreign key is on the "many" side |
| _TODO_ | | |
| _TODO_ | | |

**A rule the ERD cannot express — and where it will be enforced:**

- _TODO_
