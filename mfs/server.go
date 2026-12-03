package main

import (
	"context"
	"database/sql"
	"errors"
	"log/slog"
	"net/http"
	"time"

	"github.com/google/uuid"
	"github.com/labstack/echo/v5"
	"github.com/labstack/echo/v5/middleware"

	"github.com/sayeed1999/mfs-next/mfs/ledger"
	mcpserver "github.com/sayeed1999/mfs-next/mfs/mcp-server"
)

const (
	headerRequestID = "X-Request-ID"
	ctxRequestID    = "request_id"
	healthTimeout   = 3 * time.Second
)

// apiError is the contract error body.
type apiError struct {
	Error apiErrorBody `json:"error"`
}

type apiErrorBody struct {
	Code    string `json:"code"`
	Message string `json:"message"`
	Details []any  `json:"details"`
}

// newServer wires Echo: middleware, /health, and /mcp backed by the ledger.
func newServer(db *sql.DB, log *slog.Logger) *echo.Echo {
	e := echo.NewWithConfig(echo.Config{Logger: log, HTTPErrorHandler: errorHandler(log)})
	e.Use(requestID(), requestLog(log), middleware.Recover())

	e.GET("/health", healthHandler(db))

	provider := newLedgerTools(ledger.NewService(db, log))
	e.Any("/mcp", echo.WrapHandler(mcpserver.NewHandler(provider, log)))
	return e
}

func healthHandler(db *sql.DB) echo.HandlerFunc {
	return func(c *echo.Context) error {
		ctx, cancel := context.WithTimeout(c.Request().Context(), healthTimeout)
		defer cancel()
		var one int
		if err := db.QueryRowContext(ctx, "SELECT 1").Scan(&one); err != nil {
			return err
		}
		return c.JSON(http.StatusOK, map[string]string{"status": "ok"})
	}
}

// requestID takes X-Request-ID from the request, or makes one, and echoes it back.
func requestID() echo.MiddlewareFunc {
	return func(next echo.HandlerFunc) echo.HandlerFunc {
		return func(c *echo.Context) error {
			id := c.Request().Header.Get(headerRequestID)
			if id == "" || len(id) > 128 {
				id = uuid.NewString()
			}
			c.Set(ctxRequestID, id)
			c.SetRequest(c.Request().WithContext(ledger.WithRequestID(c.Request().Context(), id)))
			c.Response().Header().Set(headerRequestID, id)
			return next(c)
		}
	}
}

// requestLog writes one JSON line per request.
func requestLog(log *slog.Logger) echo.MiddlewareFunc {
	return func(next echo.HandlerFunc) echo.HandlerFunc {
		return func(c *echo.Context) error {
			start := time.Now()
			err := next(c)
			if err != nil {
				c.Echo().HTTPErrorHandler(c, err)
			}
			_, status := echo.ResolveResponseStatus(c.Response(), nil)
			id, _ := c.Get(ctxRequestID).(string)
			attrs := []any{
				"request_id", id,
				"method", c.Request().Method,
				"path", c.Request().URL.Path,
				"status", status,
				"duration_ms", time.Since(start).Milliseconds(),
			}
			if status >= http.StatusInternalServerError {
				log.Error("request", append(attrs, "error", errString(err))...)
			} else {
				log.Info("request", attrs...)
			}
			return nil
		}
	}
}

func errString(err error) string {
	if err == nil {
		return ""
	}
	return err.Error()
}

// errorHandler writes every error in the contract format; never a stack trace.
func errorHandler(log *slog.Logger) echo.HTTPErrorHandler {
	return func(c *echo.Context, err error) {
		if r, _ := echo.UnwrapResponse(c.Response()); r != nil && r.Committed {
			return
		}
		status := echo.StatusCode(err)
		if status == 0 {
			status = http.StatusInternalServerError
		}
		body := apiErrorBody{Code: "INTERNAL_ERROR", Message: "Something went wrong.", Details: []any{}}
		switch {
		case status == http.StatusNotFound:
			body.Code, body.Message = "NOT_FOUND", "Unknown route."
		case status == http.StatusMethodNotAllowed:
			body.Code, body.Message = "NOT_FOUND", "Unknown route."
		case status < http.StatusInternalServerError:
			body.Code, body.Message = "VALIDATION_ERROR", "The request breaks the contract."
		default:
			status = http.StatusInternalServerError
			if !errors.Is(err, context.Canceled) {
				log.Error("unhandled error", "path", c.Request().URL.Path, "error", err)
			}
		}
		if status == http.StatusMethodNotAllowed {
			status = http.StatusNotFound
		}
		if werr := c.JSON(status, apiError{Error: body}); werr != nil {
			log.Error("write error response", "error", werr)
		}
	}
}
