<?php

// Read once here; ProjectsConfig::validate checks every value at boot and
// names the variable, never its value, when one is wrong.
return [
    'rates_url' => env('PROJECTS_RATES_URL'),
    'upstream_timeout' => env('PROJECTS_UPSTREAM_TIMEOUT', '2'),
    'body_limit' => env('PROJECTS_BODY_LIMIT', '16384'),
    'requests_per_minute' => env('PROJECTS_REQUESTS_PER_MINUTE', '600'),
];
