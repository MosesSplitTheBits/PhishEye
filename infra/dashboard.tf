locals {
  alb = ["LoadBalancer", aws_lb.main.arn_suffix]
  db  = ["DBInstanceIdentifier", aws_db_instance.main.identifier]

  # Symptoms on top, causes below. Read it left to right, row by row
  charts = [
    { title = "1. Errors (5xx)", stat = "Sum", metrics = [
      concat(["AWS/ApplicationELB", "HTTPCode_ELB_5XX_Count"], local.alb, [{ label = "Load balancer" }]),
      concat(["AWS/ApplicationELB", "HTTPCode_Target_5XX_Count"], local.alb, [{ label = "App" }]),
    ] },
    { title = "2. Requests", stat = "Sum", metrics = [
      concat(["AWS/ApplicationELB", "RequestCount"], local.alb, [{ label = "Requests" }]),
    ] },
    # p95: 95% of requests were faster than this. An average hides the slow ones
    { title = "3. Response time (seconds)", stat = "p95", metrics = [
      concat(["AWS/ApplicationELB", "TargetResponseTime"], local.alb, [{ label = "Typical (p50)", stat = "p50" }]),
      concat(["AWS/ApplicationELB", "TargetResponseTime"], local.alb, [{ label = "Slow (p95)" }]),
    ] },
    { title = "4. Healthy servers", stat = "Minimum", metrics = [
      concat(["AWS/ApplicationELB", "HealthyHostCount", "TargetGroup", aws_lb_target_group.app.arn_suffix],
      local.alb, [{ label = "Healthy servers" }]),
    ] },
    # A search, because new servers get new ids. It finds every server in the region
    { title = "5. CPU per server (%)", stat = "Average", metrics = [
      [{ expression = "SEARCH('{AWS/EC2,InstanceId} MetricName=\"CPUUtilization\"', 'Average', 60)", id = "cpu" }],
    ] },
    { title = "6. Database", stat = "Average", metrics = [
      concat(["AWS/RDS", "CPUUtilization"], local.db, [{ label = "CPU (%)" }]),
      concat(["AWS/RDS", "DatabaseConnections"], local.db, [{ label = "Connections (right)", yAxis = "right" }]),
    ] },
    { title = "7. Emails with findings, by category", stat = "Sum", metrics = [
      for category, filter in aws_cloudwatch_log_metric_filter.findings :
      ["PhishEye", filter.metric_transformation[0].name, { label = category }]
    ] },
    { title = "Scans that were not saved", stat = "Sum", metrics = [
      ["PhishEye", "failed-saves", { label = "Failed saves" }],
    ] },
  ]
}

resource "aws_cloudwatch_dashboard" "main" {
  dashboard_name = "phisheye"

  # The page is 24 columns wide: two charts in each row, then one wide table
  dashboard_body = jsonencode({
    widgets = concat([for i, chart in local.charts : {
      type   = "metric"
      x      = i % 2 * 12
      y      = floor(i / 2) * 6
      width  = 12
      height = 6
      properties = {
        title   = chart.title
        region  = "eu-north-1"
        stat    = chart.stat
        period  = 60
        metrics = chart.metrics
        yAxis   = { left = { min = 0 }, right = { min = 0 } }
      }
      }], [{
      # From graph to code: which checks are behind a jump in chart 7
      type   = "log"
      x      = 0
      y      = 24
      width  = 24
      height = 6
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
    }])
  })
}
