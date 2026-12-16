<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('approvals', function (Blueprint $table) {
            $table->uuid('id')->primary()->default(DB::raw('gen_random_uuid()'));
            $table->foreignUuid('report_id')->constrained('reports')->cascadeOnDelete();
            $table->foreignUuid('investigation_id')->constrained('investigations')->cascadeOnDelete();
            $table->string('proposed_action_type', 100);
            $table->jsonb('proposed_action_payload');
            $table->string('status', 30)->default('PENDING');
            $table->text('user_feedback')->nullable();
            $table->timestampTz('decided_at')->nullable();
            $table->timestampTz('created_at')->useCurrent();

            $table->index('report_id', 'idx_approvals_report_id');
        });

        DB::statement(<<<'SQL'
            ALTER TABLE approvals ADD CONSTRAINT approvals_status_check
            CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'MODIFIED'))
            SQL);
    }

    public function down(): void
    {
        Schema::dropIfExists('approvals');
    }
};
