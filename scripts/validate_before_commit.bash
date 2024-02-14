#!/usr/bin/bash

SOURCES=$(pwd)/eopf
TESTS=$(pwd)/tests
SPELL_WARNING_THRESHOLD=350

# typing
echo "Starting typing analysis"
pip install .[typing]
python -m mypy ${SOURCES}
code=$?
if [ $code -ne 0 ];
then
    echo "error on typing check !!!"
else
    echo "Done"
fi


# spell-check
echo "Starting spell-check analysis"
pip install .[doc]
# Check for spelling warnings.
sphinx-build -b spelling docs/source docs/build/spelling
# Is there any spell warnings?
SPELL_WARNINGS=`find docs/build/spelling -type f -name "*.spelling" -exec cat {} \; | wc -l`
echo "${SPELL_WARNINGS} spell warnings have been detected"
# The number of warnings are compared to a configurable threshold
# to only raise a job warning if new spell warnings are introduced.
# Testing only the presence of spell warnings would propably leave the job
# constantly in the warning state, polluting new spell warnings and other
# jobs in the warning status.
# By checking for new spell warnings, we hope that they will be corrected
# as they are introduced, or that the threshold is increased if the
# new spell warnings cannot be fixed.
if [[ "${SPELL_WARNINGS}" -gt "${SPELL_WARNING_THRESHOLD}" ]]; then
    echo "Error: Spell warning threshold (${SPELL_WARNING_THRESHOLD}) has been exceeded"
    echo "Error: Please fix the warnings or increase the threshold"
    exit 1
else
    echo "Done"
fi


#complexity
echo "Starting complexity analysis"
pip install .[complexity]
python -m xenon --max-average B --max-modules C --max-absolute D ${SOURCES}
code=$?
if [ $code -ne 0 ];
then
    echo "error on complexity check !!!"
else
    echo "Done"
fi

# docs cov
echo "Starting doc covs analysis"
pip install .[doc-cov]
docstr-coverage -f -P -m -F 30 ${SOURCES} -b docstrcov.svg
code=$?
if [ $code -ne 0 ];
then
    echo "error on docs cov check !!!"
else
    echo "Done"
fi


# formater
echo "Starting formater checks"
pip install .[formatter]
python -m black --check --diff .
code=$?
if [ $code -ne 0 ];
then
    echo "error on formatter check !!!"
    exit 1
else
    echo "Done"
fi
python -m isort ${SOURCES} ${TESTS} --check --diff
code=$?
if [ $code -ne 0 ];
then
    echo "error on formatter check !!!"
    exit 1
else
    echo "Done"
fi

# linter
echo "Starting linter analysis"
pip install .[linter]
python -m flake8 ${SOURCES} ${TESTS} --output-file linter.txt
python -m flake8 ${SOURCES} ${TESTS}
if [ $code -ne 0 ];
then
    echo "error on linter check !!!"
    exit 1
else
    echo "Done"
fi
