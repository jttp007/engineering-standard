<?php

namespace App\Http\Controllers;

use App\Projects\Problems;
use Illuminate\Http\JsonResponse;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Log;
use Throwable;

final class ProbeController
{
    public function live(): JsonResponse
    {
        return new JsonResponse(['status' => 'ok']);
    }

    /** Ready only when the database answers. */
    public function ready(): JsonResponse
    {
        try {
            DB::select('select 1');
        } catch (Throwable $e) {
            Log::warning('readiness check failed: '.$e::class);

            return Problems::response(503);
        }

        return new JsonResponse(['status' => 'ready']);
    }
}
