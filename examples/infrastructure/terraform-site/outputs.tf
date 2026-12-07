output "bucket" {
  description = "Upload the built site here; only the distribution can read it."
  value       = aws_s3_bucket.site.id
}

output "distribution_id" {
  description = "Invalidate this distribution after a deploy that changes cached paths."
  value       = aws_cloudfront_distribution.site.id
}
