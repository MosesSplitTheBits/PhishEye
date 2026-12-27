locals {
  alb = ["LoadBalancer", aws_lb.main.arn_suffix]
  db  = ["DBInstanceIdentifier", aws_db_instance.main.identifier]

  # Section 1. The page is 24 columns wide: x, y and width place each chart
  service_charts = [
    { title = "Errors (5xx)", x = 0, y = 2, width = 6, stat = "Sum", metrics = [
      concat(["AWS/ApplicationELB", "HTTPCode_ELB_5XX_Count"], local.alb, [{ label = "Load balancer" }]),
      concat(["AWS/ApplicationELB", "HTTPCode_Target_5XX_Count"], local.alb, [{ label = "App" }]),
    ] },
    { title = "Requests", x = 6, y = 2, width = 6, stat = "Sum", metrics = [
      concat(["AWS/ApplicationELB", "RequestCount"], local.alb, [{ label = "Requests" }]),
    ] },
    # p95: 95% of requests were faster than this. An average hides the slow ones
    { title = "Response time (seconds)", x = 12, y = 2, width = 6, stat = "p95", metrics = [
      concat(["AWS/ApplicationELB", "TargetResponseTime"], local.alb, [{ label = "Typical (p50)", stat = "p50" }]),
      concat(["AWS/ApplicationELB", "TargetResponseTime"], local.alb, [{ label = "Slow (p95)" }]),
    ] },
    { title = "Healthy servers", x = 18, y = 2, width = 6, stat = "Minimum", metrics = [
      concat(["AWS/ApplicationELB", "HealthyHostCount", "TargetGroup", aws_lb_target_group.app.arn_suffix],
      local.alb, [{ label = "Healthy servers" }]),
    ] },
    # A search, because new servers get new ids.
    # REMOVE_EMPTY hides servers with no data in the time range on screen
    { title = "CPU per server (%)", x = 0, y = 8, width = 8, stat = "Average", metrics = [
      [{ expression = "REMOVE_EMPTY(SEARCH('{AWS/EC2,InstanceId} MetricName=\"CPUUtilization\"', 'Average', 60))", id = "cpu", label = "" }],
    ] },
    { title = "Database", x = 8, y = 8, width = 8, stat = "Average", metrics = [
      concat(["AWS/RDS", "CPUUtilization"], local.db, [{ label = "CPU (%)" }]),
      concat(["AWS/RDS", "DatabaseConnections"], local.db, [{ label = "Connections (right)", yAxis = "right" }]),
    ] },
    { title = "Scans that were not saved", x = 16, y = 8, width = 8, stat = "Sum", metrics = [
      ["PhishEye", "failed-saves", { label = "Failed saves" }],
    ] },
  ]

  # Section 2: one chart for each category, from left to right
  category_charts = [
    { category = "identity", color = "#338ced" },
    { category = "links", color = "#e76624" },
    { category = "content", color = "#00a888" },
    { category = "attachments", color = "#d28e05" },
  ]
}

resource "aws_cloudwatch_dashboard" "main" {
  dashboard_name = "phisheye"

  dashboard_body = jsonencode({
    widgets = concat(
      [{
        type       = "text"
        x          = 0, y = 0, width = 24, height = 2
        properties = { markdown = "# 1. Is the service working?\nAlarms: errors, healthy servers, failed saves" }
      }],

      [for chart in local.service_charts : {
        type = "metric"
        x    = chart.x, y = chart.y, width = chart.width, height = 6
        properties = {
          title   = chart.title
          region  = "eu-north-1"
          stat    = chart.stat
          period  = 60
          metrics = chart.metrics
          yAxis   = { left = { min = 0 }, right = { min = 0 } }
        }
      }],

      [{
        type       = "text"
        x          = 0, y = 14, width = 24, height = 2
        properties = { markdown = "# 2. Do the answers make sense?\n% of scanned emails where each category found something. No alarms here" }
      }],

      [for i, chart in local.category_charts : {
        type = "metric"
        x    = i * 6, y = 16, width = 6, height = 6
        properties = {
          title   = chart.category
          region  = "eu-north-1"
          stat    = "Sum"
          period  = 60
          stacked = true # fills the area under the line
          yAxis   = { left = { min = 0, max = 100 } }
          # Percent, so more traffic alone doesn't move the line. FLOOR drops the decimals.
          # IF skips the minutes with no emails, so there is no division by zero
          metrics = [
            [{ expression = "FLOOR(100 * IF(scans, found) / scans)", label = "now: $${LAST}%", color = chart.color }],
            ["PhishEye", "findings-${chart.category}", { id = "found", visible = false }],
            ["PhishEye", "scans", { id = "scans", visible = false }],
          ]
        }
      }],

      [{
        type = "text"
        x    = 0, y = 22, width = 24, height = 4
        properties = { markdown = <<-EOT
          **If a chart moves, it is a question, not proof of a bug:**
          1. Look at the table: which check is behind it?
          2. New version at the same time? Go back to the previous one.
          3. No new version? Read a few emails and tell the detector's owner.
        EOT
        }
      }],

      [{
        # From chart to code: search for the name of the check in the project
        type = "log"
        x    = 0, y = 26, width = 24, height = 6
        properties = {
          title  = "Which checks fired"
          region = "eu-north-1"
          view   = "table"
          query  = <<-EOT
            SOURCE '${aws_cloudwatch_log_group.app.name}'
            | filter @message like 'Scan finished'
            | parse @message 'Scan finished: *' as checks
            | stats count(*) as emails by checks
            | sort emails desc
          EOT
        }
      }]
    )
  })
}
