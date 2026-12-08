<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('api_tokens', function (Blueprint $table): void {
            $table->id();
            $table->char('token_sha256', 64)->unique();
            $table->string('tenant_id', 40);
            $table->string('user_id', 40);
            $table->timestamps();
        });

        Schema::create('projects', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->string('tenant_id', 40)->index();
            $table->string('created_by', 40);
            $table->string('name', 100);
            $table->unsignedBigInteger('budget_cents');
            $table->timestamps();
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('projects');
        Schema::dropIfExists('api_tokens');
    }
};
