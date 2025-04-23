.. _exception_handling:

How to define and handle exceptions of a processor
===================================================

In order to handle the return codes in the triggering all the exceptions raised by the processor should
derive from :py:class:`~eopf.exceptions.errors.ExceptionWithExitCode`. Default exit code is set to 1.

In case an error is critical and will prevent any further processing the exception should derive from
:py:class:`~eopf.exceptions.errors.CriticalException`

Any other Exceptions not derived from the CPM one will not be handled by the ErrorPolicy
in :py:class:`~eopf.exceptions.error_handling.ErrorPolicy` and thus will likely to have the standard python behaviour
in case they are not catched, i.e the FAIL_FAST as it will directly stop the execution.


Depending on the triggering error policy the processing will continue or will be stopped :

    - "FAIL_FAST": Execution will stop at first exception encountered, default value
    - "FAIL_ON_CRITICAL": Execution will stop at first critical exception but will continue on all the other.
       An exception will be raise anyway at the end if an exception occurred during the processing.
       In this case the exit_code will be the highest exit code of all the exceptions
    - "BEST_EFFORT": Execution will not stop at any exceptions and will continue unless a unrecoverable system
       critical exception is raised.
