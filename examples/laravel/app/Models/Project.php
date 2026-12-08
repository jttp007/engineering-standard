<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Concerns\HasUuids;
use Illuminate\Database\Eloquent\Model;

/**
 * @property string $id
 * @property string $tenant_id
 * @property string $created_by
 * @property string $name
 * @property int $budget_cents
 */
final class Project extends Model
{
    use HasUuids; // UUIDv7 in Laravel 12 and later

    /** Only these come from input; tenant_id and created_by are set by the controller. */
    protected $fillable = ['name', 'budget_cents'];

    protected function casts(): array
    {
        return ['budget_cents' => 'integer'];
    }

    /** Another tenant's project and a missing one look the same: null. */
    public static function findForTenant(string $tenantId, string $id): ?self
    {
        if (preg_match('/^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/D', $id) !== 1) {
            return null;
        }

        return self::query()->where('tenant_id', $tenantId)->whereKey($id)->first();
    }

    /** @return array{id: string, name: string, budgetCents: int} */
    public function view(): array
    {
        return ['id' => $this->id, 'name' => $this->name, 'budgetCents' => $this->budget_cents];
    }
}
