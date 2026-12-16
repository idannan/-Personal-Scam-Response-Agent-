<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    /**
     * Append-only audit trail (SDD: "Immutable Audit Logging", ERD:113).
     * CREATE OR REPLACE / IF EXISTS keep this migration idempotent under
     * `migrate:fresh`, which drops tables but not the standalone function.
     */
    public function up(): void
    {
        Schema::create('audit_logs', function (Blueprint $table) {
            $table->uuid('id')->primary()->default(DB::raw('gen_random_uuid()'));
            $table->foreignUuid('report_id')->nullable()
                ->constrained('reports')->nullOnDelete();
            $table->string('actor_type', 50);
            $table->string('actor_id', 255);
            $table->string('action', 100);
            $table->jsonb('payload')->nullable();
            $table->timestampTz('created_at')->useCurrent();
        });

        DB::statement(<<<'SQL'
            CREATE OR REPLACE FUNCTION pulih_audit_logs_immutable() RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'audit_logs is append-only (blocked: %)', TG_OP;
            END;
            $$ LANGUAGE plpgsql
            SQL);
        DB::statement(<<<'SQL'
            DROP TRIGGER IF EXISTS audit_logs_no_update_delete ON audit_logs
            SQL);
        DB::statement(<<<'SQL'
            CREATE TRIGGER audit_logs_no_update_delete
            BEFORE UPDATE OR DELETE ON audit_logs
            FOR EACH ROW EXECUTE FUNCTION pulih_audit_logs_immutable()
            SQL);
        DB::statement(<<<'SQL'
            DROP TRIGGER IF EXISTS audit_logs_no_truncate ON audit_logs
            SQL);
        DB::statement(<<<'SQL'
            CREATE TRIGGER audit_logs_no_truncate
            BEFORE TRUNCATE ON audit_logs
            FOR EACH STATEMENT EXECUTE FUNCTION pulih_audit_logs_immutable()
            SQL);
    }

    public function down(): void
    {
        DB::statement('DROP TRIGGER IF EXISTS audit_logs_no_truncate ON audit_logs');
        DB::statement('DROP TRIGGER IF EXISTS audit_logs_no_update_delete ON audit_logs');
        DB::statement('DROP FUNCTION IF EXISTS pulih_audit_logs_immutable()');

        Schema::dropIfExists('audit_logs');
    }
};
