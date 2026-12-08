<?php

// Laravel 12 and later serve the "local" disk at /storage/{path} (GET, and
// PUT for uploads) with signed URLs unless "serve" is false. This API does
// not serve files, so the disk has no routes.
return [
    'default' => 'local',
    'disks' => [
        'local' => [
            'driver' => 'local',
            'root' => storage_path('app/private'),
            'serve' => false,
            'throw' => true,
        ],
    ],
];
