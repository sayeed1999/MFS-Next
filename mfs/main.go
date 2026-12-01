package main

import (
	"context"
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/labstack/echo/v5"

	"github.com/sayeed1999/mfs-next/mfs/seed"
)

// shutdownTimeout bounds graceful shutdown on SIGTERM.
const shutdownTimeout = 10 * time.Second

const usage = "usage: mfs serve | migrate | seed"

func main() {
	if len(os.Args) != 2 {
		fmt.Fprintln(os.Stderr, usage)
		os.Exit(2)
	}
	cfg, err := loadConfig()
	if err != nil {
		fmt.Fprintln(os.Stderr, "config:", err)
		os.Exit(1)
	}
	log := newLogger(cfg.Server.LogLevel)
	if err := run(os.Args[1], cfg, log); err != nil {
		log.Error("mfs failed", "command", os.Args[1], "error", err)
		os.Exit(1)
	}
}

func run(command string, cfg Config, log *slog.Logger) error {
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM, os.Interrupt)
	defer stop()

	switch command {
	case "migrate", "seed", "serve":
	default:
		return errors.New(usage)
	}

	db, err := openDB(ctx, cfg.Database.URL)
	if err != nil {
		return err
	}
	defer func() { _ = db.Close() }()

	switch command {
	case "migrate":
		if err := migrateUp(db); err != nil {
			return err
		}
		log.Info("migrations applied")
	case "seed":
		if err := seed.SeedIfEmpty(ctx, db, cfg.Database.SeedMode); err != nil {
			return err
		}
		log.Info("seed done", "seed_mode", cfg.Database.SeedMode)
	case "serve":
		e := newServer(db, log)
		sc := echo.StartConfig{
			Address:         fmt.Sprintf(":%d", cfg.Server.Port),
			HideBanner:      true,
			HidePort:        true,
			GracefulTimeout: shutdownTimeout,
			OnShutdownError: func(err error) { log.Error("graceful shutdown failed", "error", err) },
		}
		log.Info("mfs serving", "port", cfg.Server.Port)
		if err := sc.Start(ctx, e); err != nil && !errors.Is(err, http.ErrServerClosed) {
			return err
		}
		log.Info("mfs stopped")
	}
	return nil
}
