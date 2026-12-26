# --- Logs: the container's output leaves the server, so it survives a dead server ---

resource "aws_cloudwatch_log_group" "app" {
  name              = "/phisheye/app"
  retention_in_days = 7
}

# --- Metrics that we make from log lines ---

# One metric per category: how many emails it found something in
resource "aws_cloudwatch_log_metric_filter" "findings" {
  for_each       = toset(["identity", "links", "attachments", "content"])
  name           = "phisheye-findings-${each.key}"
  log_group_name = aws_cloudwatch_log_group.app.name
  pattern        = "\"Scan finished\" \"${each.key}/\"" # both must be in the line

  metric_transformation {
    namespace     = "PhishEye"
    name          = "findings-${each.key}"
    value         = "1"
    default_value = "0" # no match means 0, not a hole in the graph
  }
}

# All scans. The dashboard divides by it, so no default of 0:
# with no emails there is no point, instead of a division by zero
resource "aws_cloudwatch_log_metric_filter" "scans" {
  name           = "phisheye-scans"
  log_group_name = aws_cloudwatch_log_group.app.name
  pattern        = "\"Scan finished\""

  metric_transformation {
    namespace = "PhishEye"
    name      = "scans"
    value     = "1"
  }
}

# The user still gets a result when saving fails, so only the log shows it
resource "aws_cloudwatch_log_metric_filter" "failed_saves" {
  name           = "phisheye-failed-saves"
  log_group_name = aws_cloudwatch_log_group.app.name
  pattern        = "\"Could not save the scan\""

  metric_transformation {
    namespace     = "PhishEye"
    name          = "failed-saves"
    value         = "1"
    default_value = "0"
  }
}

# --- Alarms. All go to one mailbox, and the name says how urgent it is ---

resource "aws_sns_topic" "alerts" {
  name = "phisheye-alerts"
}

# Amazon sends a confirmation email first. No alerts arrive until its link is clicked
resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

# Wake up: more than 5% of requests fail, 3 minutes in a row
resource "aws_cloudwatch_metric_alarm" "errors" {
  alarm_name          = "URGENT-phisheye-errors"
  alarm_description   = "More than 5% of requests fail, 3 minutes in a row."
  comparison_operator = "GreaterThanThreshold"
  threshold           = 5 # percent
  evaluation_periods  = 3
  treat_missing_data  = "notBreaching" # no visitors is not a failure
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]

  # From 20 requests a minute, one error alone is never more than 5%
  metric_query {
    id          = "error_percent"
    label       = "Errors (%)"
    expression  = "IF(requests >= 20, 100 * (FILL(app, 0) + FILL(alb, 0)) / requests, 0)"
    return_data = true
  }

  # The three numbers that go into the formula, each a total per minute
  dynamic "metric_query" {
    for_each = {
      requests = "RequestCount"
      app      = "HTTPCode_Target_5XX_Count" # our code failed
      alb      = "HTTPCode_ELB_5XX_Count"    # no answer from a server
    }
    content {
      id = metric_query.key
      metric {
        namespace   = "AWS/ApplicationELB"
        metric_name = metric_query.value
        dimensions  = { LoadBalancer = aws_lb.main.arn_suffix }
        stat        = "Sum"
        period      = 60
      }
    }
  }
}

# Wake up: no servers at all, or one server that never got its partner back
resource "aws_cloudwatch_metric_alarm" "healthy_servers" {
  for_each = {
    no-servers = { below = 1, minutes = 1, text = "No healthy server. The site is down." }
    one-server = { below = 2, minutes = 10, text = "Only one healthy server for 10 minutes. The replacement failed." }
  }

  alarm_name          = "URGENT-phisheye-${each.key}"
  alarm_description   = each.value.text
  namespace           = "AWS/ApplicationELB"
  metric_name         = "HealthyHostCount"
  statistic           = "Minimum"
  comparison_operator = "LessThanThreshold"
  threshold           = each.value.below
  period              = 60
  evaluation_periods  = each.value.minutes
  treat_missing_data  = "breaching" # no servers in the group means no data
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]

  dimensions = {
    LoadBalancer = aws_lb.main.arn_suffix
    TargetGroup  = aws_lb_target_group.app.arn_suffix
  }

  # Created after the servers and deleted before them, so apply and destroy stay quiet
  depends_on = [aws_autoscaling_group.app]
}

# Can wait for the morning: the site works, but the history is losing scans
resource "aws_cloudwatch_metric_alarm" "failed_saves" {
  alarm_name          = "MORNING-phisheye-failed-saves"
  alarm_description   = "Scans work but are not saved. Check the database and its password."
  namespace           = "PhishEye"
  metric_name         = "failed-saves"
  statistic           = "Sum"
  comparison_operator = "GreaterThanThreshold"
  threshold           = 0
  period              = 300
  evaluation_periods  = 1
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

# Can wait for the morning: the site works, but we can't see inside it.
# Health checks write lines all the time, so in a healthy system silence is a problem
resource "aws_cloudwatch_metric_alarm" "no_logs" {
  alarm_name          = "MORNING-phisheye-no-logs"
  alarm_description   = "No log lines arrive from any server. Check the servers' permission to write logs."
  namespace           = "AWS/Logs"
  metric_name         = "IncomingLogEvents"
  dimensions          = { LogGroupName = aws_cloudwatch_log_group.app.name }
  statistic           = "Sum"
  comparison_operator = "LessThanThreshold"
  threshold           = 1
  period              = 60
  evaluation_periods  = 5
  treat_missing_data  = "breaching" # no lines means no data, not 0
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn] # tells us when we can see again

  # Created after the servers and deleted before them, like the alarms above
  depends_on = [aws_autoscaling_group.app]
}
