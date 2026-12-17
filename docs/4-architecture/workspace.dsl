workspace "Pharmacy Reservation" "Medicine reservation and pickup tracking for a local pharmacy chain." {

    model {
        patient = person "Patient" "Searches medicines by branch, reserves packs for pickup, and cancels unused reservations"
        pharmacist = person "Pharmacist" "Updates branch stock, prepares reserved packs, and completes pickups at the counter"

        pharmacyReservation = softwareSystem "Pharmacy Reservation" "Medicine reservation and pickup tracking for a local pharmacy chain" {
            webApp = container "Web App" "Browser interface for patients and pharmacists; no business rules" "HTML, JavaScript" "Browser"
            api = container "API" "REST API enforcing reservation limits, stock availability, and life-cycle transitions" "Python"
            database = container "Database" "Stores branches, medicines, categories, stock levels, users, and reservations" "SQLite" "Database"
        }

        smsGateway = softwareSystem "SMS Gateway" "Delivers reservation confirmations, pickup codes, and cancellation or expiry notices" "External"

        patient -> webApp "Searches medicines, reserves packs, and cancels reservations using"
        pharmacist -> webApp "Prepares reservations, records pickups, and updates stock using"
        webApp -> api "Sends requests to" "JSON/HTTP"
        api -> database "Reads and writes inventory and reservations in" "SQL"
        api -> smsGateway "Sends patient SMS notifications through" "HTTPS"
    }

    views {
        systemContext pharmacyReservation "context" {
            include *
            autolayout tb
        }
        container pharmacyReservation "containers" {
            include *
            autolayout tb
        }
        styles {
            element "Person" {
                shape Person
                background #08427b
                color #ffffff
            }
            element "Software System" {
                background #1168bd
                color #ffffff
            }
            element "External" {
                background #8a8a8a
                color #ffffff
            }
            element "Container" {
                background #438dd5
                color #ffffff
            }
            element "Database" {
                shape Cylinder
            }
            element "Browser" {
                shape WebBrowser
            }
        }
    }
}
