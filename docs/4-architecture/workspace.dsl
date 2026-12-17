workspace "Name of Your System" "One sentence: what the system is for." {

    model {
        roleOne = person "Role One" "What this person wants from the system"
        roleTwo = person "Role Two" "What this person wants from the system"

        yourSystem = softwareSystem "Name of Your System" "What the system does, in one sentence" {
            webApp = container "Web App" "What the users see and do here" "HTML, JavaScript" "Browser"
            api = container "API" "The business rules of the system" "Python"
            database = container "Database" "What the system remembers" "SQLite" "Database"
        }

        externalSystem = softwareSystem "External System" "What it does for your system" "External"

        roleOne -> webApp "Does something with"
        roleTwo -> webApp "Does something else with"
        webApp -> api "Calls" "JSON/HTTP"
        api -> database "Reads and writes" "SQL"
        api -> externalSystem "Sends something through" "HTTPS"
    }

    views {
        systemContext yourSystem "context" {
            include *
            autolayout tb
        }
        container yourSystem "containers" {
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
