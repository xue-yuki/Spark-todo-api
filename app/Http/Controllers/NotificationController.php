<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Carbon\Carbon;

class NotificationController extends Controller
{
    /**
     * Timezone WIB (Asia/Jakarta)
     */
    private const TIMEZONE = 'Asia/Jakarta';

    /**
     * Jam pengiriman notifikasi harian
     */
    private const MORNING_HOUR = 9;  // 09:00 WIB
    private const EVENING_HOUR = 20; // 20:00 WIB

    /**
     * Batas waktu pengingat deadline (dalam jam)
     */
    private const DEADLINE_REMINDER_HOURS = 3;

    /**
     * Get all active notifications for the authenticated user.
     *
     * Computed on-the-fly — no database table needed.
     * Android app should poll this endpoint periodically.
     *
     * GET /api/notifications
     */
    public function index(Request $request)
    {
        $user = $request->user();
        $now = Carbon::now(self::TIMEZONE);
        $notifications = [];

        // --- Tipe 1: Pengingat Harian ---
        $dailyReminders = $this->getDailyReminders($user, $now);
        $notifications = array_merge($notifications, $dailyReminders);

        // --- Tipe 2: Pengingat Deadline ---
        $deadlineReminders = $this->getDeadlineReminders($user, $now);
        $notifications = array_merge($notifications, $deadlineReminders);

        return response()->json([
            'success' => true,
            'data' => [
                'notifications' => $notifications,
                'unread_count' => count($notifications),
            ],
        ], 200);
    }

    /**
     * Cek apakah user sudah mencatat tugas hari ini.
     * Jika belum, tampilkan pengingat sesuai waktu (pagi/malam).
     */
    private function getDailyReminders($user, Carbon $now): array
    {
        $notifications = [];

        // Cek apakah user sudah membuat task hari ini
        $todayStart = $now->copy()->startOfDay();
        $todayEnd = $now->copy()->endOfDay();

        $hasTasksToday = $user->tasks()
            ->whereBetween('created_at', [$todayStart, $todayEnd])
            ->exists();

        // Jika sudah ada task hari ini, tidak perlu reminder
        if ($hasTasksToday) {
            return [];
        }

        $currentHour = $now->hour;

        // Pengingat pagi (mulai jam 09:00)
        if ($currentHour >= self::MORNING_HOUR) {
            $notifications[] = [
                'type' => 'daily_reminder',
                'title' => 'Sudahkah anda mencatat tugas?',
                'message' => 'Selamat pagi! ☀️ Anda belum mencatat tugas hari ini. Yuk mulai hari yang produktif!',
                'priority' => 'low',
                'icon' => 'reminder',
                'created_at' => $now->copy()->setTime(self::MORNING_HOUR, 0)->toIso8601String(),
            ];
        }

        // Pengingat malam (mulai jam 20:00)
        if ($currentHour >= self::EVENING_HOUR) {
            $notifications[] = [
                'type' => 'daily_reminder',
                'title' => 'Sudahkah anda mencatat tugas?',
                'message' => 'Selamat malam! 🌙 Hari ini belum ada tugas yang dicatat. Rencanakan tugas untuk besok sebelum istirahat!',
                'priority' => 'low',
                'icon' => 'reminder',
                'created_at' => $now->copy()->setTime(self::EVENING_HOUR, 0)->toIso8601String(),
            ];
        }

        return $notifications;
    }

    /**
     * Cek task yang deadline-nya tinggal <= 3 jam lagi.
     * Kombinasi field `due_date` + `time` untuk menentukan deadline.
     */
    private function getDeadlineReminders($user, Carbon $now): array
    {
        $notifications = [];

        // Ambil semua task yang belum selesai, punya due_date hari ini, dan punya time
        $upcomingTasks = $user->tasks()
            ->where('done', false)
            ->whereNotNull('due_date')
            ->whereNotNull('time')
            ->whereDate('due_date', $now->toDateString())
            ->get();

        foreach ($upcomingTasks as $task) {
            // Gabungkan due_date + time menjadi Carbon datetime
            $deadline = $this->parseDeadline($task->due_date, $task->time);

            if (!$deadline) {
                continue;
            }

            // Hitung selisih waktu
            $diffInMinutes = (int) $now->diffInMinutes($deadline, false);

            // Tampilkan jika deadline belum lewat DAN tinggal <= 3 jam (180 menit)
            $maxMinutes = self::DEADLINE_REMINDER_HOURS * 60;

            if ($diffInMinutes > 0 && $diffInMinutes <= $maxMinutes) {
                $hours = intdiv($diffInMinutes, 60);
                $minutes = $diffInMinutes % 60;

                // Format pesan waktu tersisa
                $remainingText = $this->formatRemainingTime($hours, $minutes);

                $notifications[] = [
                    'type' => 'task_deadline',
                    'title' => 'Deadline mendekat! ⏰',
                    'message' => "Tugas '{$task->title}' akan jatuh tempo dalam {$remainingText} lagi!",
                    'priority' => $task->priority,
                    'icon' => 'deadline',
                    'task_id' => $task->id,
                    'task_title' => $task->title,
                    'task_tag' => $task->tag,
                    'deadline_at' => $deadline->toIso8601String(),
                    'remaining_minutes' => $diffInMinutes,
                    'created_at' => $now->toIso8601String(),
                ];
            }
        }

        // Urutkan berdasarkan sisa waktu (paling mendesak duluan)
        usort($notifications, fn($a, $b) => $a['remaining_minutes'] <=> $b['remaining_minutes']);

        return $notifications;
    }

    /**
     * Parse due_date + time string menjadi Carbon datetime (WIB)
     *
     * @param mixed $dueDate  Date dari model (sudah di-cast ke date)
     * @param string $time    Format "HH:mm" (contoh: "14:00", "09:30")
     */
    private function parseDeadline($dueDate, string $time): ?Carbon
    {
        try {
            $date = Carbon::parse($dueDate)->format('Y-m-d');
            return Carbon::createFromFormat('Y-m-d H:i', "{$date} {$time}", self::TIMEZONE);
        } catch (\Exception $e) {
            return null;
        }
    }

    /**
     * Format sisa waktu menjadi teks yang natural
     */
    private function formatRemainingTime(int $hours, int $minutes): string
    {
        if ($hours > 0 && $minutes > 0) {
            return "{$hours} jam {$minutes} menit";
        } elseif ($hours > 0) {
            return "{$hours} jam";
        } else {
            return "{$minutes} menit";
        }
    }
}
