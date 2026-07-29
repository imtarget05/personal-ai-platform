package com.personalai.platform.shared.exception;

public class ExternalServiceException extends AppException {
    public ExternalServiceException(String service, String message) {
        super("External service " + service + " error: " + message, 502);
    }
}