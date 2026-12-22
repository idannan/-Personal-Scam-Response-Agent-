<?php

namespace App\Providers;

use App\Contracts\InvestigationQueueProducerInterface;
use App\Models\Report;
use App\Models\User;
use App\Policies\ReportPolicy;
use App\Services\RedisInvestigationQueueProducer;
use Illuminate\Support\Facades\Gate;
use Illuminate\Support\ServiceProvider;

class AppServiceProvider extends ServiceProvider
{
    /**
     * Register any application services.
     */
    public function register(): void
    {
        $this->app->bind(
            InvestigationQueueProducerInterface::class,
            RedisInvestigationQueueProducer::class,
        );
    }

    /**
     * Bootstrap any application services.
     */
    public function boot(): void
    {
        Gate::policy(Report::class, ReportPolicy::class);

        Gate::define('access-admin', fn (User $user): bool => $user->isAdmin());
    }
}
