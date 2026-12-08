<?php

namespace App\Http\Controllers;

use App\Models\Project;
use App\Projects\Amount;
use App\Projects\CreateProjectInput;
use App\Projects\Identity;
use App\Projects\InvalidJson;
use App\Projects\Problems;
use App\Projects\StrictJson;
use App\Projects\StrictQuery;
use App\Rates\RatesClient;
use App\Rates\UpstreamException;
use App\Rates\UpstreamTimeoutException;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Log;

final class ProjectController
{
    public function store(Request $request): JsonResponse
    {
        $type = strtolower(trim(explode(';', (string) $request->headers->get('Content-Type'), 2)[0]));
        $encoding = strtolower((string) $request->headers->get('Content-Encoding', 'identity'));
        if ($type !== 'application/json' || $encoding !== 'identity') {
            return Problems::response(415);
        }
        // PHP has read the whole body before this runs: the web server in
        // front (client_max_body_size, LimitRequestBody) must bound it too.
        $limit = (int) config('projects.body_limit');
        $declared = $request->headers->get('Content-Length');
        $body = $request->getContent();
        if (($declared !== null && (int) $declared > $limit) || strlen($body) > $limit) {
            return Problems::response(413);
        }
        try {
            $decoded = StrictJson::decode($body);
        } catch (InvalidJson) {
            return Problems::response(400);
        }
        [$input, $errors] = CreateProjectInput::validate($decoded);
        if ($input === null) {
            return Problems::response(422, $errors);
        }
        $identity = self::identity($request);
        $project = new Project(['name' => $input['name'], 'budget_cents' => $input['budgetCents']]);
        $project->tenant_id = $identity->tenantId;
        $project->created_by = $identity->userId;
        $project->save();

        return new JsonResponse($project->view(), 201, ['Location' => '/projects/'.$project->id]);
    }

    public function show(Request $request, string $id): JsonResponse
    {
        $project = Project::findForTenant(self::identity($request)->tenantId, $id);

        return $project === null ? Problems::response(404) : new JsonResponse($project->view());
    }

    public function budget(Request $request, RatesClient $rates, string $id): JsonResponse
    {
        // 404 first: a query error must not reveal that another tenant's project exists.
        $project = Project::findForTenant(self::identity($request)->tenantId, $id);
        if ($project === null) {
            return Problems::response(404);
        }
        [$currency, $errors] = StrictQuery::currency($request->server->get('QUERY_STRING'));
        if ($currency === null) {
            return Problems::response(422, $errors);
        }
        try {
            $rate = $rates->rate($currency);
        } catch (UpstreamTimeoutException) {
            Log::warning('upstream timeout');

            return Problems::response(504);
        } catch (UpstreamException $e) {
            Log::warning('upstream error: '.$e->getMessage());

            return Problems::response(502);
        }

        return new JsonResponse(['currency' => $currency, 'amountMinor' => Amount::minor($project->budget_cents, $rate)]);
    }

    private static function identity(Request $request): Identity
    {
        return $request->attributes->get('identity');
    }
}
