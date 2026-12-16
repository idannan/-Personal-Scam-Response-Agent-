<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('investigations', function (Blueprint $table) {
            $table->uuid('id')->primary()->default(DB::raw('gen_random_uuid()'));
            $table->foreignUuid('report_id')->constrained('reports')->cascadeOnDelete();
            $table->string('thread_id', 255)->unique('idx_investigations_thread_id');
            $table->string('current_node', 100)->nullable();
            $table->string('execution_status', 50)->default('running');
            $table->text('error_message')->nullable();
            $table->timestampTz('started_at')->useCurrent();
            $table->timestampTz('completed_at')->nullable();
        });

        DB::statement(<<<'SQL'
            ALTER TABLE investigations ADD CONSTRAINT investigations_execution_status_check
            CHECK (execution_status IN ('running', 'interrupted', 'completed', 'failed'))
            SQL);
    }

    public function down(): void
    {
        Schema::dropIfExists('investigations');
    }
};
