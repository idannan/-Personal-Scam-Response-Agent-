<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('reports', function (Blueprint $table) {
            $table->uuid('id')->primary()->default(DB::raw('gen_random_uuid()'));
            $table->string('ticket_number', 50)->unique();
            $table->foreignUuid('user_id')->constrained('users')->cascadeOnDelete();
            $table->string('title', 255);
            $table->string('category', 100);
            $table->text('description')->nullable();
            $table->timestampTz('incident_date')->nullable();
            $table->string('status', 50)->default('submitted');
            $table->string('version', 20)->default('v1.0');
            $table->timestampTz('created_at')->useCurrent();
            $table->timestampTz('updated_at')->useCurrent();

            $table->index('user_id', 'idx_reports_user_id');
        });

        DB::statement(<<<'SQL'
            ALTER TABLE reports ADD CONSTRAINT reports_status_check
            CHECK (status IN ('submitted', 'processing', 'investigating',
                              'awaiting_approval', 'completed', 'failed'))
            SQL);
    }

    public function down(): void
    {
        Schema::dropIfExists('reports');
    }
};
